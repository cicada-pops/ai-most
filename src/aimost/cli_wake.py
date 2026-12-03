"""``aimost wake`` — the only writer-facing interface of the wake registry (spec delivery: "The wake registry belongs to
the bridge and is written through its CLI"): ``show``, ``add``, ``rm``, ``migrate``.

Every refusal is one line on stderr, exit 2, and nothing is written. Values given to ``--args`` and ``--cmd`` are argv
elements: one occurrence, one element, never split and never shell-parsed.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

from . import paths, wake_registry as wr
from .inbox import NAME_RE

BUNDLED = {"claude": True, "codex": False}   # name -> live


def _die(msg: str) -> int:
    print(f"aimost wake: {msg}", file=sys.stderr)
    return 2


def resolve_adapter(name: str) -> Optional[dict]:
    """``{"live": bool}`` for an adapter the writer can resolve, else None.

    TEMPORARY (group 1b): group 2 replaces this with the real discovery (``$AIMOST_ADAPTERS_DIR`` -> user dir ->
    bundled). Kept in this one function so the swap touches nothing else."""
    if name in BUNDLED:
        return {"live": BUNDLED[name]}
    if not NAME_RE.match(name):
        return None
    dirs: List[Path] = []
    if os.environ.get("AIMOST_ADAPTERS_DIR"):
        dirs.append(Path(os.environ["AIMOST_ADAPTERS_DIR"]))
    dirs.append(Path(os.path.expanduser("~")) / ".config" / "aimost" / "adapters")
    for d in dirs:
        f = d / f"{name}.py"
        if not f.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"aimost_adapter_probe_{name}", str(f))
            if spec is None or spec.loader is None:
                return None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)   # type: ignore[union-attr]
        except BaseException:   # a module that cannot import is no adapter (SystemExit included)
            return None
        return {"live": hasattr(mod, "live")}
    return None


def dispatch_unit_path() -> Path:
    from . import install
    return install.unit_dir() / "aimost-dispatch.service"


def lag_refusal() -> Optional[str]:
    """Why a migration may not run now (None = it may): the dispatch unit runs older code than this CLI, or its
    version cannot be told (no unit file, launchd, a hand-run dispatcher, a vanished directory) - fail closed."""
    from . import __version__, install
    v = install.unit_version(dispatch_unit_path())
    if v is None or v == "":
        what = "its version cannot be determined" if v is None else "its code directory is gone"
        return (f"the dispatch unit is not provably current ({what}); a migrated registry under an older reader is "
                "read as garbage roles - run `aimost setup --fix` first")
    if install._version_key(v) < install._version_key(__version__):
        return (f"the dispatch unit runs ai-most {v}, older than this {__version__}; a migrated registry under an "
                "older reader is read as garbage roles - run `aimost setup --fix` first")
    return None


def _fmt(e: Dict[str, object]) -> str:
    def j(x: object) -> str:
        return " ".join(map(str, x)) if isinstance(x, list) else "-"
    return (f"{e['name']}\tadapter={e.get('adapter') or 'claude'}\tmodel={e.get('model') or '-'}\t"
            f"args={j(e.get('args')) if e.get('args') else '-'}\tcmd={j(e['cmd']) if e.get('cmd') else '-'}\t"
            f"relaunch={e.get('relaunch') or 'warn'}")


def _show(path: Path, name: Optional[str]) -> int:
    r = wr.load(path)
    if r.error:
        print(f"{r.error}" + (f" ({r.first_bad})" if r.first_bad and r.first_bad not in r.error else ""))
        return 1
    if r.shape == "absent":
        print(f"no registry at {path}")
        return 0 if name is None else 1
    entries = dict(r.entries)
    entries.update(r.unknown_field_entries)
    if name is not None:
        if name not in entries:
            print(f"no entry {name!r} in {path}", file=sys.stderr)
            return 1
        entries = {name: entries[name]}
    for e in entries.values():
        print(_fmt(e) + ("\t(unknown fields: " + ", ".join(e["unknown_fields"]) + ")"   # type: ignore[arg-type]
                         if e.get("unknown_fields") else ""))
    if r.shape == "legacy":
        print(f"# {path} is still the old line format; `aimost wake migrate` converts it")
    return 0


def _add(path: Path, a: argparse.Namespace) -> int:
    from .dispatch import MODEL_RE
    if not NAME_RE.match(a.name):
        return _die(f"name {a.name!r} is outside the name pattern")
    if a.model is not None and not MODEL_RE.match(a.model):
        return _die(f"model {a.model!r} does not match the model pattern")
    adapter = a.adapter or "claude"
    found = resolve_adapter(adapter)
    if found is None:
        return _die(f"adapter {adapter!r} cannot be resolved")
    if a.relaunch is not None:
        if a.cmd:
            return _die("--relaunch is not asked of a `cmd` entry: its launch is the wake itself")
        if not found.get("live"):
            return _die(f"--relaunch is not asked of adapter {adapter!r}: it reports no liveness, its launch is the wake")
    entry: Dict[str, object] = {"name": a.name, "adapter": adapter, "model": a.model, "args": list(a.args or []),
                                "cmd": list(a.cmd) if a.cmd else None, "relaunch": a.relaunch or "warn"}
    if wr.load(path).shape == "legacy":
        why = lag_refusal()
        if why:
            return _die(why)

    def fn(entries: Dict[str, wr.Entry]) -> None:
        entries[a.name] = entry
    try:
        wr.update(path, fn)
    except wr.Refuse as e:
        return _die(str(e))
    print(f"{a.name}: written to {path}")
    return 0


def _rm(path: Path, name: str) -> int:
    missing: List[bool] = []
    if wr.load(path).shape == "legacy":
        why = lag_refusal()
        if why:
            return _die(why)

    def fn(entries: Dict[str, wr.Entry]) -> None:
        if name in entries:
            del entries[name]
        else:
            missing.append(True)
    try:
        if wr.load(path).shape == "absent":
            return _die(f"no entry {name!r}: there is no registry at {path}")
        wr.update(path, fn)
    except wr.Refuse as e:
        return _die(str(e))
    print(f"{name}: no such entry (nothing changed)" if missing else f"{name}: removed")
    return 0


def _migrate(path: Path) -> int:
    r = wr.load(path)
    if r.shape == "absent":
        print(f"no registry at {path}: nothing to migrate")
        return 0
    if r.shape == "neither":
        return _die(f"{r.error}; nothing converted - fix that line, or retire the file and rebuild it with "
                    "`aimost wake add`")
    if r.shape == "toml":
        if r.version > wr.SUPPORTED_VERSION:
            return _die(f"{r.error}")
        print(f"{path} is already version {r.version}: nothing to migrate")
        return 0
    why = lag_refusal()
    if why:
        return _die(why)

    def fn(entries: Dict[str, wr.Entry]) -> Dict[str, wr.Entry]:
        return wr.convert_legacy(path.read_text(encoding="utf-8"))
    try:
        wr.update(path, fn)
    except wr.Refuse as e:
        return _die(f"{path}:{e.line}: {e}" if e.line else str(e))
    print(f"{path}: migrated to version {wr.SUPPORTED_VERSION}")
    return 0


def _glue(argv: List[str]) -> List[str]:
    """``--args -C`` would read ``-C`` as an option: bind the value of a repeatable flag to it as ``--args=-C``."""
    out: List[str] = []
    i = 0
    while i < len(argv):
        if argv[i] in ("--args", "--cmd") and i + 1 < len(argv):
            out.append(f"{argv[i]}={argv[i + 1]}")
            i += 2
        else:
            out.append(argv[i])
            i += 1
    return out


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser(prog="aimost wake", description="The wake registry: roles the dispatcher may wake.")
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("show", help="print the entries, or why the registry does not load")
    s.add_argument("name", nargs="?")
    d = sub.add_parser("add", help="add an entry, or replace the one of that name")
    d.add_argument("name")
    d.add_argument("--adapter")
    d.add_argument("--model")
    d.add_argument("--args", action="append", help="one launch argument per occurrence")
    d.add_argument("--cmd", action="append", help="one argv element of a black-box launch per occurrence")
    d.add_argument("--relaunch", choices=list(wr.RELAUNCH))
    r = sub.add_parser("rm", help="remove an entry")
    r.add_argument("name")
    sub.add_parser("migrate", help="convert the old line format in place")
    try:
        a = p.parse_args(_glue(argv))
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    path = paths.wake_list()
    if a.action == "show":
        return _show(path, a.name)
    if a.action == "add":
        return _add(path, a)
    if a.action == "rm":
        return _rm(path, a.name)
    return _migrate(path)
