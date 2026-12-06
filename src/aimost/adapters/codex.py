"""The bundled ``codex`` adapter: ``codex exec resume <session> <prompt>``, fire-and-forget (no liveness).

The role resolves to a session only through the adapter's own map under the bridge's state directory
(``adapters/codex-sessions.json``), never through what Codex recorded last (``--last`` is a stranger's session). The map
has two writers: a session joins it when it first speaks to the bridge through its hook, which names the session and the
role (``note_session``, called by the hook); a resume this adapter launches keeps the entry it resolved through.
A codex session is recorded in the directory it started in, so the entry pins it in ``args`` (``-C <dir>``); with none
pinned the role has no session of its name."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

from .. import paths

NAME = "codex"
MODEL_FLAG = "-m"
# ``compact`` is the harness's; ``wake-up`` and ``self-compact`` are the plugin's, typed into any pane.
LIFECYCLE = ("compact", "wake-up", "self-compact")

# The facts the authority guards read (a hook reads them from this module without calling a discovered adapter).
# Codex's file tool, ``apply_patch``, is not listed until its patch parser is: in a peer turn it is refused as unlisted.
WRITE_TOOLS = {"Bash": "shell"}
READ_TOOLS = ()


def role_of(hook_input: dict) -> Optional[str]:
    """``AIMOST_ROLE``: the variable its hook already uses to name the role to the bridge."""
    return os.environ.get("AIMOST_ROLE") or None


def turn_origin(hook_input: dict, since: float) -> str:
    """Codex has no turn source the bridge reads yet: ``unknown``, so the marks decide."""
    return "unknown"


def refuse(reason: str) -> Tuple[str, str, int]:
    """Exit code 2 with the reason on stderr."""
    return "", reason + "\n", 2


_dropped_logged = False


def codex_bin() -> str:
    return os.environ.get("AIMOST_CODEX_BIN") or "codex"


def map_file() -> Path:
    return paths.state_dir() / "adapters" / "codex-sessions.json"


def _read() -> Dict[str, str]:
    try:
        d = json.loads(map_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in d.items()} if isinstance(d, dict) else {}


@contextmanager
def _locked() -> Iterator[None]:
    d = paths.private_dir(map_file().parent)
    with open(d / "codex-sessions.lock", "a") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        yield


def note_session(role: str, session_id: str) -> None:
    """A codex session names its role to the bridge through its hook: it joins the map (the first to speak keeps the
    entry — a second session naming the same role does not take the role over). Never raises: the hook must not fail."""
    if not role or not session_id:
        return
    try:
        if role in _read():
            return
        with _locked():
            m = _read()
            if role in m:
                return
            m[role] = session_id
            f = map_file()
            tmp = f.with_name(f.name + ".tmp")
            tmp.write_text(json.dumps(m, sort_keys=True), encoding="utf-8")
            tmp.replace(f)
    except OSError:
        pass


def find(name: str) -> Optional[str]:
    return _read().get(name)


def hint(name: str) -> str:
    return (f"`codex` in its directory with `AIMOST_ROLE={name}` set so its hook names the role (it then joins the map "
            f"this adapter resumes by), and `aimost wake add {name} --adapter codex --args -C --args <dir>`")


def _pinned_dir(args: List[str]) -> Optional[str]:
    for i, a in enumerate(args):
        if a in ("-C", "--cd") and i + 1 < len(args):
            return args[i + 1]
        if a.startswith("--cd="):
            return a[5:]
    return None


def _log(msg: str) -> None:
    from .. import dispatch
    dispatch.log(msg)


def wake(name: str, *, model: Optional[str], args: List[str], flags: dict, unread: int) -> Optional[Tuple[List[str], str]]:
    global _dropped_logged
    sid = find(name)
    d = _pinned_dir([str(x) for x in args])
    if not sid or not d:
        return None   # never the harness's most recent session; no pinned directory = a guess, reported as no session
    binary = codex_bin()
    if shutil.which(binary) is None:   # the one synchronous failure a detached launch can report
        raise RuntimeError(f"the codex binary {binary!r} is not on PATH")
    if (flags.get("args") or flags.get("settings")) and not _dropped_logged:
        _dropped_logged = True
        _log("codex adapter: the owner's session flags (AIMOST_WAKE_ARGS, --settings) are Claude's and are not applied")
    from .. import dispatch
    argv = [binary, "exec"] + [str(x) for x in args]
    if model:
        argv += [MODEL_FLAG, model]
    argv += ["resume", sid, dispatch.wake_prompt(name, unread)]
    return argv, os.path.expanduser(d)
