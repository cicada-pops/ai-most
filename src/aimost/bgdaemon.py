"""The harness daemon in a unit of its own (spec: delivery, "The memory cap applies to what it bounds").

``claude --bg`` hands every session to one harness daemon, started on demand by whichever client comes first. Started by a
wake, it would sit in that launch's uncapped scope with every session it hosts. So ``aimost setup`` installs the user
unit ``aimost-claude-daemon.service`` (``claude daemon run`` under ``MemoryMax`` = the setting ``bg-mem`` and
``MemorySwapMax=0``), and the dispatcher starts it before it resumes a role of an adapter that names it (``DAEMON_UNIT``).

The setting ``bg-mem``: ``AIMOST_BG_MEM``, else the file ``<config>/bg-mem``, else ``50%`` (of the machine's memory, which
systemd reads itself); a size (``24G``), a share (``40%``) or ``off`` — no unit, launches as before. ``aimost wake bg-mem``
shows it or sets it, and a new size reaches the running unit at once (``set-property --runtime``), so no background
session is restarted.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, List, Optional

from . import install, paths

UNIT = "aimost-claude-daemon.service"
DEFAULT = "50%"
START_TIMEOUT_S = 15
_SIZE = re.compile(r"(?:\d+(?:\.\d+)?[KMGT]?|(?:100|\d{1,2})(?:\.\d+)?%)")

TEMPLATE = """[Unit]
Description=aimost — the Claude Code daemon of background sessions, under one memory cap

[Service]
ExecStart=@CLAUDE@ daemon run
Environment=PATH=@PATH@
Restart=always
RestartSec=5
MemoryMax=@BG_MEM@
MemorySwapMax=0
"""


def setting_file() -> Path:
    return paths.config_dir() / "bg-mem"


def valid(v: str) -> bool:
    return v == "off" or bool(_SIZE.fullmatch(v))


def setting() -> str:
    """The cap: AIMOST_BG_MEM, else <config>/bg-mem, else 50%. A value that is not a size, a share or ``off`` is the
    default (the file is the owner's; ``aimost wake bg-mem`` never writes one)."""
    v = (os.environ.get("AIMOST_BG_MEM") or "").strip()
    if not v:
        try:
            v = setting_file().read_text(encoding="utf-8").strip()
        except OSError:
            v = ""
    return v if v and valid(v) else DEFAULT


def unit_path() -> Path:
    return install.unit_dir() / UNIT


def _claude() -> str:
    return shutil.which(os.environ.get("AIMOST_CLAUDE_BIN", "claude")) or "claude"


def render(cap: str) -> str:
    vals = dict(install.values(), CLAUDE=_claude(), BG_MEM=cap)
    return install.render(TEMPLATE, vals)


def _ctl(*args: str, timeout: Optional[float] = None) -> "subprocess.CompletedProcess":
    return subprocess.run([install.systemctl(), "--user", *args], capture_output=True, text=True, timeout=timeout)


def install_unit(out: Callable[[str], None] = print) -> bool:
    """Write the unit for the current setting, or remove it when the setting is ``off``. True — the file changed (the
    caller reloads systemd)."""
    cap = setting()
    p = unit_path()
    if cap == "off":
        if p.exists():
            p.unlink()
            out(f"- {p} (bg-mem off)")
            return True
        return False
    if install.write_if_changed(p, render(cap)):
        out(f"+ {p}")
        return True
    return False


def ensure(unit: str, log: Callable[[str], None]) -> None:
    """Before a hands-off launch: start the daemon's unit when it is installed and not active. A failure is one log line;
    the launch goes on either way (a session without a cap beats a role never woken)."""
    if setting() == "off" or not (install.unit_dir() / unit).exists():
        return
    try:
        if _ctl("is-active", "-q", unit).returncode == 0:
            return
        if running_outside(unit):
            return             # a daemon started before the unit: a second one is not started next to it (setup --check)
        r = _ctl("start", unit, timeout=START_TIMEOUT_S)
        if r.returncode != 0:
            log(f"the daemon's unit {unit} did not start (exit {r.returncode}): {(r.stderr or '').strip()[:200]} — "
                f"the session is resumed without its cap")
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"the daemon's unit {unit} did not start ({type(e).__name__}) — the session is resumed without its cap")


def _human(n: int) -> str:
    for unit in ("T", "G", "M", "K"):
        size = {"T": 1 << 40, "G": 1 << 30, "M": 1 << 20, "K": 1 << 10}[unit]
        if n >= size:
            return f"{n / size:.1f}{unit}"
    return f"{n}B"


def current_use() -> Optional[int]:
    try:
        r = _ctl("show", UNIT, "-p", "MemoryCurrent")
        v = (r.stdout or "").strip().partition("=")[2]
        return int(v) if v.isdigit() else None
    except (OSError, ValueError):
        return None


def set_cap(value: Optional[str], out: Callable[[str], None] = print) -> int:
    """``aimost wake bg-mem [<size>|off]``: without a value — print the setting; with one — write the file, render the
    unit, reload systemd and move the running unit's limit live. 64 — not a size, a share or ``off``."""
    if value is None:
        src = "AIMOST_BG_MEM" if (os.environ.get("AIMOST_BG_MEM") or "").strip() else \
            (str(setting_file()) if setting_file().exists() else "default")
        out(f"bg-mem {setting()} ({src})")
        return 0
    value = value.strip()
    if not valid(value):
        out(f"aimost wake bg-mem: {value!r} is not a size (24G), a share of the memory (40%) or off")
        return 64
    paths.private_dir(setting_file().parent)
    setting_file().write_text(value + "\n", encoding="utf-8")
    if (os.environ.get("AIMOST_BG_MEM") or "").strip():
        out("! AIMOST_BG_MEM is set in this environment and wins over the file")
    install_unit(out)
    try:
        _ctl("daemon-reload")
        if value == "off":
            out(f"bg-mem off: no unit; a running {UNIT} keeps going until it is stopped "
                f"({install.systemctl()} --user stop {UNIT} ends the background sessions it hosts)")
            return 0
        use = current_use()
        if use is not None:
            out(f"{UNIT} uses {_human(use)} now; the new cap is {value}")
        if _ctl("is-active", "-q", UNIT).returncode == 0:
            _ctl("set-property", "--runtime", UNIT, f"MemoryMax={value}")
            out(f"bg-mem {value}: applied to the running unit, no session restarted")
        else:
            out(f"bg-mem {value}: the unit is not running; the dispatcher starts it before the next resume")
    except OSError as e:
        out(f"! systemctl: {e}")
    return 0


def _daemon_pids() -> List[int]:
    out = []
    for d in Path("/proc").glob("[0-9]*"):
        try:
            argv = (d / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if b"daemon" in argv and b"run" in argv and any(a.endswith(b"claude") or b"claude-code" in a or
                                                        a.endswith(b"claude.exe") for a in argv[:2]):
            out.append(int(d.name))
    return out


def running_outside(unit: str = UNIT) -> List[int]:
    """The pids of a Claude Code daemon that runs outside ``unit`` — one started on demand before the unit existed."""
    out = []
    for pid in _daemon_pids():
        try:
            if f"/{unit}" not in Path(f"/proc/{pid}/cgroup").read_text():
                out.append(pid)
        except OSError:
            continue
    return out


def check(out: Callable[[str], None] = print) -> int:
    """``aimost setup --check``: where the running harness daemon lives. 1 — outside the unit."""
    if setting() == "off" or not unit_path().exists():
        return 0
    pids = _daemon_pids()
    if not pids:
        out(f"  ✓ no Claude Code daemon running; the dispatcher starts {UNIT} before the next resume")
        return 0
    bad = 0
    for pid in pids:
        try:
            cg = Path(f"/proc/{pid}/cgroup").read_text()
        except OSError:
            continue
        if f"/{UNIT}" in cg:
            out(f"  ✓ the Claude Code daemon (pid {pid}) runs in {UNIT} under bg-mem {setting()}")
        else:
            out(f"  ✗ the Claude Code daemon (pid {pid}) runs outside {UNIT}, with no cap of its own — move it at a quiet "
                f"moment (it ends the background sessions; they come back on their next wake): "
                f"claude daemon stop --any && {install.systemctl()} --user start {UNIT}")
            bad = 1
    return bad
