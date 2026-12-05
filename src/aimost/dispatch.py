"""Wake dispatcher: policy only — whom to wake and when (spec: delivery — "Waking an idle or closed session", "A
resumed session is the same session", "The wake log records reading, not launching", "A harness adapter owns the way its
sessions launch", session mode).

The delivery hook hands events to a session that is running a turn; the dispatcher covers the rest, every pass. The
closed launch is a harness adapter's (``adapters``: the command that resumes the role's session); what stays here is
the bridge's Claude Code support — the ``claude -p`` message nudge and the ``crossSessionInbound`` hint — and the
policy around any launch. Liveness is asked of the role's adapter, for every harness alike (``live``: ``none`` | ``idle``
| ``busy`` | ``waiting`` | None); the dispatcher reads no session list and no transcript for it:

    live and idle (the adapter's word) → an inter-session message "N new in inbox — /inbox", sent by
        a ``claude -p`` whose model is the courier (``wakecourier``: a loopback server that plays the one scripted turn,
        no tokens, no provider) — the standard path, independent of the terminal. A target that refuses is the wake's
        failure; a fault of the courier itself (the harness changed its protocol) is a failure of kind ``courier`` and
        the same pass goes on with the model messenger — a short ``claude -p`` on a cheap model, which carries
        ``$AIMOST_WAKE_ARGS`` and the role's ``--settings`` so it runs where the role runs; ``AIMOST_WAKE_COURIER=model``
        makes it the only path;
    live and busy → nothing (the hook delivers); an adapter that knows a busy session's turn has ended says ``idle``
        (the bundled ``claude`` one does, with AIMOST_BUSY_QUIET_S);
    live and waiting for a person (a permission prompt) → nothing: it needs a person, not a message;
    closed, in the registry → the entry's own ``cmd`` (a black box: env AIMOST_WAKE_ROLE, AIMOST_WAKE_COUNT,
        AIMOST_WAKE_PROMPT; 60 s), or the command its adapter returns, as the entry's ``relaunch`` allows: ``on`` resumes,
        ``off`` leaves the events waiting (a log line at most once an hour, no DM), ``warn`` (absent) launches nothing and
        tells the owner once per batch of new events; an adapter without liveness is fire-and-forget — started detached,
        once per batch, the inbox cursor is the whole verdict;
    closed, no registry entry or no session behind the name → the owner gets "nobody to wake" in a DM from the role's
        bot, once per batch, with the start hint of the adapter.

The registry (``paths.wake_list()``, TOML; the old line format is still read) is read by ``wake_registry``; an entry with
fields this bridge does not know is not woken and the owner is told. When an adapter's ``live`` does not answer, that
harness's roles are left alone for the pass (never resumed blind) while ``cmd`` and other-adapter wakes go on.

A session is woken at most once per AIMOST_WAKE_MIN_S (120 s) and only for inbox lines that arrived since the last wake —
except a closed session of a harness that reports its end, with unread events, that was last woken by a message (it ended
meanwhile): it is resumed, a repeated resume at most every AIMOST_RESUME_RETRY_S (900 s); a fire-and-forget role is
re-fired only per batch of new events. A session in CLI mode is woken only for an unread local peer message and only when it is live and idle (never launched). A wake that failed to launch is retried on
the next pass; a launched wake is never retried by itself — the log says whether the inbox cursor moved within
AIMOST_WAKE_VERIFY_S (300 s). The same kind failing AIMOST_WAKE_ALERT_N (5) times in a row per role is a defect, not bad
luck: one ``ALERT`` log line and one DM to the owner per streak (re-alert at earliest every AIMOST_WAKE_ALERT_COOLDOWN_S,
3600 s; the streak survives restarts in ``wake-failures.json``). Wakes run in their own systemd scope (a detached launch:
a transient unit with the same memory cap) where a user systemd exists, not inside the dispatcher's service cgroup (its
memory cap would kill the woken session).

State next to the inboxes: ``<role>.woke`` "<lines> <time> [mode]", ``<role>.verify`` "<time> <cursor> <mode>",
``<role>.cli-log``, ``<role>.relaunch-log``; log — ``dispatch.log``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from . import activity, adapters, connections, inbox, paths, trace, turn_origin, wakecourier

MODEL_RE = re.compile(r"^[a-z0-9][a-z0-9.-]*$")


def _env_f(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def wake_timeout() -> float:
    """The bound of one launch and of every call into an adapter (AIMOST_WAKE_TIMEOUT_S, 60 s)."""
    return _env_f("AIMOST_WAKE_TIMEOUT_S", 60)


def claude_bin() -> str:
    return os.environ.get("AIMOST_CLAUDE_BIN") or "claude"


def log(msg: str) -> None:
    d = paths.private_dir(paths.inbox_dir())
    with open(d / "dispatch.log", "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")


# ── wake list ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _cmd_text(cmd: List[str]) -> str:
    """An entry's ``cmd`` argv as the one shell text the closed-wake path runs (``sh -c``): the legacy ``sh -c <text>``
    gives its text back verbatim, any other argv is quoted element by element — no element is ever shell syntax."""
    if len(cmd) == 3 and cmd[:2] == ["sh", "-c"]:
        return cmd[2]
    return " ".join(shlex.quote(x) for x in cmd)


def _write_json(f: Path, obj) -> None:
    """Atomically (a torn file would read as "no state" and repeat the DM)."""
    try:
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps(obj), encoding="utf-8")
        tmp.replace(f)
    except OSError:
        pass


def _read_json(f: Path) -> dict:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


_DM_RETRY_S = 600   # an unsent registry DM is tried again after this pause, not every 5-second pass


def _alert_state_file() -> Path:
    return paths.private_dir(paths.inbox_dir()) / "registry-alert.json"


def _unreadable_registry(p: Path, r) -> None:
    """A registry the bridge cannot read at all is an owner-level failure, not a role's: one ALERT line and one DM to the
    owner per change of the file's content (a hash, not the mtime, which a touching writer resets for nothing)."""
    try:
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
    except OSError:
        digest = "unreadable"
    f = _alert_state_file()
    st = _read_json(f)
    now = time.time()
    same = st.get("hash") == digest
    if same and (st.get("sent") or now - float(st.get("tried") or 0) < _DM_RETRY_S):
        return
    if not same:
        log(f"ALERT wake registry {p} does not load — nobody is woken: {r.error}")
    text = (f"🔁 The wake registry {p} cannot be read, so the dispatcher wakes nobody: {r.error}. "
            "Fix the file (`aimost wake show` says what it sees); this message comes again only after the file changes.")
    sent = _dm_owner(text)
    if not sent:
        log("wake registry: the DM to the owner did not go out (no relay bot, or the post failed), tried again later")
    _write_json(f, {"hash": digest, "sent": sent, "tried": now})   # after the DM: an unsent one is tried again


def _dm_owner(text: str) -> bool:
    """A DM to the owner through the first connection that has a relay bot (the registry's failures belong to no role,
    so no role's bot can speak)."""
    for name, c in sorted(connections.connections().items()):
        relay = (c.get("RELAY") or "").strip()
        if not relay or not connections.bots(c).get(relay):
            continue
        try:
            res = subprocess.run(post_argv() + ["--via", name, "--channel", "dm", "--plain", text], capture_output=True,
                                 text=True, timeout=30, env=dict(os.environ, AIMOST_ROLE=relay))
            return res.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    return False


def _clear_registry_alert() -> None:
    try:
        _alert_state_file().unlink()
    except OSError:
        pass


def _unknown_state_file() -> Path:
    return paths.private_dir(paths.inbox_dir()) / "registry-unknown.json"


def _tell_unknown_fields(p: Path, unknown: Dict[str, dict]) -> None:
    """Entries with fields this bridge does not know are not woken — silence over them is a half-configuration. The
    telling is not a per-pass message: one ALERT line per role at most once an hour, one owner DM per entry until the
    file's content (a hash, not the mtime) changes."""
    f = _unknown_state_file()
    if not unknown:
        try:
            f.unlink()
        except OSError:
            pass
        return
    try:
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
    except OSError:
        digest = "unreadable"
    old = _read_json(f)
    st = json.loads(json.dumps(old))
    if st.get("hash") != digest:
        st["hash"], st["dm"], st["tried"] = digest, [], {}
    st.setdefault("dm", [])
    tried = {k: v for k, v in (st.get("tried") or {}).items() if k in unknown}
    alerts = {k: v for k, v in (st.get("alert") or {}).items() if k in unknown}
    now = time.time()
    for role, e in sorted(unknown.items()):
        fields = ", ".join(str(x) for x in e.get("unknown_fields") or [])
        if now - float(alerts.get(role, 0)) >= 3600:
            alerts[role] = now
            log(f"ALERT wake registry {p}: the entry {role!r} has fields this bridge does not know ({fields}) — "
                f"{role} is not woken")
        if role not in st["dm"] and now - float(tried.get(role, 0)) >= _DM_RETRY_S:
            text = (f"🔁 The wake registry {p} has an entry for {role} with fields this bridge does not know ({fields}), "
                    f"so {role} is not woken. Update the bridge or remove the field (`aimost wake show` says what it "
                    "sees); this message comes again only after the file changes.")
            if _dm_owner(text):
                st["dm"].append(role)   # remembered only once it went out: an unsent DM is tried again
                tried.pop(role, None)
            else:
                tried[role] = now
                log("wake registry: the DM to the owner did not go out (no relay bot, or the post failed), tried again later")
    st["alert"], st["tried"] = alerts, tried
    if st != old:
        _write_json(f, st)


def _load_registry() -> Tuple[Dict[str, dict], Set[str], bool]:
    """(role → wake entry, roles whose entry carries unknown fields, registry unreadable) from ``wake_registry.load``;
    a registry that does not load wakes nobody and reaches the owner once, not every role."""
    from . import wake_registry
    p = paths.wake_list()
    r = wake_registry.load(p)
    if r.error:
        _unreadable_registry(p, r)
        _tell_unknown_fields(p, {})
        return {}, set(), True
    _clear_registry_alert()
    for w in r.warnings:
        log(f"wake registry {p}: {w}")
    _tell_unknown_fields(p, r.unknown_field_entries)
    out: Dict[str, dict] = {}
    for role, e in r.entries.items():
        cmd = e.get("cmd")
        out[role] = {"listed": not cmd, "model": e.get("model"), "cmd": _cmd_text(cmd) if cmd else None,   # type: ignore[arg-type]
                     "argv": list(cmd) if cmd else None,   # type: ignore[call-overload]
                     "adapter": e.get("adapter") or "claude", "args": list(e.get("args") or []),   # type: ignore[call-overload]
                     "relaunch": e.get("relaunch") or "warn"}
    return out, set(r.unknown_field_entries), False


def wake_entries() -> Dict[str, dict]:
    """role → {"listed": bool (an adapter entry, not a ``cmd``), "model", "cmd": str|None, "argv": the ``cmd`` argv,
    "adapter", "args", "relaunch"}, from the registry (the old line format loads as before)."""
    return _load_registry()[0]


# ── sessions ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def agents_list(timeout: float = 20) -> Optional[list]:
    """``claude agents --json``; [] without Claude Code (only command wakes then), None if it did not answer."""
    try:
        r = subprocess.run([claude_bin(), "agents", "--json"], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return []
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    try:
        a = json.loads(r.stdout or "[]")
    except ValueError:
        return None
    return a if isinstance(a, list) else None


def live(agents: list, name: str) -> List[dict]:
    """Entries of the role that are alive: a finished background session stays listed without a status."""
    return [a for a in agents if isinstance(a, dict) and a.get("name") == name and a.get("status") is not None]


def cli_refusal(role: str, agents: Optional[list] = None) -> Optional[str]:
    """The one reason a role's live session may not be labelled ``cli``, or None. A background session has no terminal
    anybody reads; a session that is not live is nobody's to judge, so the label stays the owner's. Both doors —
    ``aimost inbox mode`` and ``/agent mode`` — ask here."""
    if agents is None:
        agents = agents_list() or []
    if any(a.get("kind") == "background" for a in live(agents, role)):
        return f"refused: {role} is a background session — in cli mode nobody reads its terminal."
    return None


def status(agents: list, name: str) -> str:
    st = [a.get("status") for a in live(agents, name)]
    if not st:
        return "none"
    if "waiting" in st:
        return "waiting"
    return "idle" if "idle" in st else "busy"


def _projects() -> Path:
    return connections._claude_root() / "projects"


def transcript_of(sid: str) -> Optional[Path]:
    hits = sorted(_projects().glob(f"*/{sid}.jsonl")) if sid else []
    return hits[0] if hits else None


# ── running a wake ─────────────────────────────────────────────────────────────────────────────────────────────────────
_scope_ok: Optional[bool] = None


def _scope_available() -> bool:
    global _scope_ok
    if os.environ.get("AIMOST_WAKE_NO_SCOPE"):
        return False
    if _scope_ok is None:
        _scope_ok = bool(shutil.which("systemd-run")) and subprocess.run(
            ["systemctl", "--user", "show-environment"], capture_output=True).returncode == 0 \
            if shutil.which("systemctl") else False
    return _scope_ok


def wake_run(name: str, argv: List[str], cwd: str, timeout: Optional[float] = None,
             env: Optional[dict] = None) -> int:
    """Run a wake command in its own scope (memory cap AIMOST_WAKE_MEM, 4G); returns the exit code (124 on timeout)."""
    if _scope_available():
        unit = f"aimost-wake-{re.sub(r'[^A-Za-z0-9_-]', '_', name)}-{time.time_ns()}"
        argv = ["systemd-run", "--user", "--scope", "--quiet", "--collect", f"--unit={unit}",
                "-p", f"MemoryMax={os.environ.get('AIMOST_WAKE_MEM', '4G')}", "-p", "MemorySwapMax=0", "--"] + argv
    try:
        with open(paths.inbox_dir() / "dispatch.log", "a") as logf:
            return subprocess.run(argv, cwd=cwd, timeout=timeout, env=env, stdin=subprocess.DEVNULL,
                                  stdout=logf, stderr=logf).returncode
    except subprocess.TimeoutExpired:
        return 124
    except OSError:
        return 127


_children: List["subprocess.Popen"] = []


def _reap() -> None:
    _children[:] = [c for c in _children if c.poll() is None]


def _detached_env(name: str) -> Dict[str, str]:
    """What a detached launch gets, the same on both paths (a transient unit and the plain child): the dispatcher's
    PATH and PYTHONPATH, its bridge settings (``AIMOST_*``), HOME and the XDG dirs — not the rest of its environment —
    and ``AIMOST_ROLE``, by which the resumed session's hook names its role."""
    keep = {k: v for k, v in os.environ.items()
            if k in ("PATH", "PYTHONPATH", "HOME", "LANG") or k.startswith(("AIMOST_", "XDG_"))}
    keep["AIMOST_ROLE"] = name
    return keep


def wake_detached(name: str, argv: List[str], cwd: str) -> int:
    """Start a fire-and-forget launch and do not await it: no exit code to judge, no timeout (the inbox cursor is the
    verdict). With a user systemd it is a transient unit with the same memory cap (a detached launch cannot ride
    ``systemd-run --scope``, which stays attached to the dispatcher); the return code is only that of the hand-off —
    0 enqueued/started, 124 the hand-off did not answer (the unit may be queued: the caller does not launch again),
    127 not startable."""
    env = _detached_env(name)
    if _scope_available():
        unit = f"aimost-wake-{re.sub(r'[^A-Za-z0-9_-]', '_', name)}-{time.time_ns()}"
        argv = ["systemd-run", "--user", "--quiet", "--collect", f"--unit={unit}", f"--working-directory={cwd}"] + \
            [f"--setenv={k}={v}" for k, v in sorted(env.items())] + \
            ["-p", f"MemoryMax={os.environ.get('AIMOST_WAKE_MEM', '4G')}", "-p", "MemorySwapMax=0", "--"] + argv
        try:
            return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=30).returncode
        except subprocess.TimeoutExpired:
            return 124
        except OSError:
            return 127
    _reap()
    try:
        with open(paths.inbox_dir() / "dispatch.log", "a") as logf:
            _children.append(subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=logf,
                                              stderr=logf, start_new_session=True))
        return 0
    except OSError:
        return 127


# ── per-role state ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _read(p: Path) -> List[str]:
    try:
        return p.read_text().split()
    except OSError:
        return []


# ── the decision log (``trace``): every helper swallows everything, none is on the path of a wake ────────────────────────
_wake_memo: Dict[str, tuple] = {}      # role → (code, first, last) of the batch already told; one skip per unread batch


def _range(box: inbox.Inbox) -> Optional[List[int]]:
    """The unread lines of the role: the line after the cursor to the last one."""
    last = len(box._lines())
    return [box.cursor() + 1, last] if last > box.cursor() else None


def _skip(box: inbox.Inbox, reason: str, **data: object) -> None:
    """A wake the dispatcher did not make, with the reason — once per role and unread batch (the memo is by reason and
    range, so a five-second pass over the same batch writes nothing)."""
    try:
        rng = _range(box)
        key = (reason, tuple(rng or ()), data.get("source"))
        if _wake_memo.get(box.name) == key:
            return
        _wake_memo[box.name] = key
        trace.record("wake-skipped", src="dispatch", role=box.name, lines=rng, data=dict(data, reason=reason))
    except Exception:
        pass


def _sent(box: inbox.Inbox, kind: str, adapter: str, rc: Optional[int] = 0, result: Optional[str] = None) -> None:
    """A wake the dispatcher made: its kind, the adapter and how the call ended (never the command line). Held events that
    the opening of the hours hands over are named first (``released``, through the inbox's one writer)."""
    try:
        _wake_memo.pop(box.name, None)
        res = result or ("ok" if rc == 0 else "timeout" if rc == 124 else "failed")
        held = [i for i, e in box._visible() if e.get("held")] if box.hours_open() else []
        if held:
            box.trace_released(min(held), max(held), "dispatch")
        trace.record("wake-sent", src="dispatch", role=box.name, lines=_range(box),
                     data={"kind": kind, "adapter": adapter, "result": res})
    except Exception:
        pass


def _verdict(box: inbox.Inbox, mode: str, seconds: int, read: bool) -> None:
    try:
        kind = "launch" if mode.startswith("adapter:") else mode
        d: Dict[str, object] = {"result": "read" if read else "not-read", "seconds": seconds, "kind": kind}
        if not read and mode == "message":
            d["hint"] = "crossSessionInbound"
        trace.record("wake-verdict", src="dispatch", role=box.name, data=d)
    except Exception:
        pass


def _write(p: Path, *fields) -> None:
    p.write_text(" ".join(str(x) for x in fields) + "\n")


def armed(box: inbox.Inbox, mode: str) -> None:
    # a launch still waiting for its verdict is judged by the cursor now, before this one overwrites it: with events
    # outpacing the window every launch would otherwise lose its verdict, and the streak never grows
    verify(box, final=True)
    _write(box.dir / f"{box.name}.verify", int(time.time()), box.cursor(), mode)


def verify(box: inbox.Inbox, final: bool = False) -> None:
    """Did the wake land: only a moved cursor proves it (a launched ``claude -p`` may be held by the permission mode).
    The verdict of a fire-and-forget adapter launch (mode ``adapter:<name>``) also feeds the failure streak — for it the
    cursor is the only evidence."""
    vf = box.dir / f"{box.name}.verify"
    v = _read(vf)
    if not v:
        return
    t0, cur0, mode = int(v[0]), int(v[1]) if len(v) > 1 else 0, v[2] if len(v) > 2 else "?"
    age = int(time.time()) - t0
    fed = mode.startswith("adapter:")
    shown = "adapter" if fed else mode
    if box.cursor() > cur0:
        log(f"wake {box.name} — read within {age} s ({shown})")
        _verdict(box, mode, age, True)
        vf.unlink(missing_ok=True)
        if fed:
            _feed_streak(box, mode[len("adapter:"):], True)
    elif final or age >= _env_f("AIMOST_WAKE_VERIFY_S", 300):
        # a message wake can also die silently in the receiver: Claude Code holds an inbound inter-session
        # message for review when the sender's permission mode class differs (crossSessionInbound) — name it
        hint = (" — a held inbound message? the receiver gates cross-session messages unless its settings "
                "accept them (crossSessionInbound) or match the sender's permission mode"
                if mode == "message" else "")
        log(f"wake {box.name} — NOT read within {age} s ({shown}): the wake did not land{hint}")
        _verdict(box, mode, age, False)
        vf.unlink(missing_ok=True)
        if fed:
            _feed_streak(box, mode[len("adapter:"):], False)


def _feed_streak(box: inbox.Inbox, aname: str, read: bool) -> None:
    try:
        mod = adapters.load(aname)
    except adapters.AdapterError:
        return
    adapters.feed_streak(box, mod, read, box.count())


def wake_prompt(name: str, n: int) -> str:
    return (f"{turn_origin.WAKE_PREFIX} {name}: {n} new in the inbox. Read them with `aimost inbox unread {name} --ack` and "
            f"answer in the thread of each event (`AIMOST_ROLE={name} aimost post --via <via> --thread <thread> …`).")


def post_argv() -> List[str]:
    b = os.environ.get("AIMOST_POST_BIN")
    return shlex.split(b) if b else [sys.executable, "-m", "aimost", "post"]


def orphan(box: inbox.Inbox, n: int, why: str, hint: Optional[str] = None, reason: str = "nobody") -> None:
    """Events wait and nobody can be woken — tell the owner in a DM from the role's bot (no bot or connection — log only)."""
    log(f"wake {box.name} ({n}): nobody to wake — {why}")
    _skip(box, reason)
    via = _last_via(box)
    if not via:
        return
    # the owner's own words about starting win over the adapter's hint
    hint = os.environ.get("AIMOST_WAKE_HINT") or hint or \
        "`claude -n {role}` in its directory, or `aimost wake add {role}`"
    text = (f"✋ {box.name}: {n} unread in the inbox, but there is nobody to wake — {why}. Start it: "
            + hint.replace("{role}", box.name) + ".")
    try:
        # --plain: the text is the tool's own, one line — the layout check (code 11) would refuse it for a long session
        # name, and the owner would never learn that the session has nobody to wake it
        r = subprocess.run(post_argv() + ["--via", via, "--channel", "dm", "--plain", text], capture_output=True, text=True,
                           timeout=30, env=dict(os.environ, AIMOST_ROLE=box.name))
        ok = r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    if not ok:
        log(f"wake {box.name}: the DM to the owner did not go out")


def _last_via(box: inbox.Inbox) -> str:
    via = ""
    for _, e in box._events(max(0, len(box._lines()) - 50), len(box._lines())):
        via = str(e.get("via") or via)
    return via


# ── failure streak ───────────────────────────────────────────────────────────────────────────────────────────────────
def _streaks() -> dict:
    try:
        return json.loads((paths.private_dir(paths.inbox_dir()) / "wake-failures.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_alerted_in_pass: set = set()   # the roles the owner was already told, in this pass, that events are not delivered
_pending_courier: dict = {}     # name -> (box, kind, streak, note): a courier alert waits for the end of the pass


def wake_ok(name: str, kind: str) -> None:
    st = _streaks()
    if st.pop(f"{name}{kind}", None) is not None:
        _save_streaks(st)


def wake_failed(name: str, kind: str, box: inbox.Inbox, n: int, note: str = "") -> None:
    """One failure is ordinary and stays in the log; a streak of the same kind is a defect — one DM per streak: from the
    role's bot, or, when it cannot speak (no connection named, the post failed), the relay DM of the registry alerts.
    ``note`` is added to the alert text (a harness version change that likely caused it)."""
    key = f"{name}{kind}"
    st = _streaks()
    rec = st.setdefault(key, {"streak": 0, "alerted": 0})
    rec["streak"] += 1
    now = time.time()
    if rec["streak"] >= int(_env_f("AIMOST_WAKE_ALERT_N", 5)) and now - rec.get("alerted", 0) >= _env_f(
            "AIMOST_WAKE_ALERT_COOLDOWN_S", 3600):
        if kind == "courier":
            # whether the model messenger really delivers is known only when the pass is over: the alert waits for it
            _pending_courier[name] = (box, key, rec["streak"], note)
        elif name in _alerted_in_pass:   # not stamped: nothing was sent
            log(f"ALERT wake {name}: {rec['streak']} failures in a row ({kind}) — events are not delivered")
            log(f"wake {name}: no second alert in this pass (the first one covers it)")
        else:
            rec["alerted"] = now
            _alerted_in_pass.add(name)
            _pending_courier.pop(name, None)   # "events are not delivered" says more than "the courier is at fault"
            log(f"ALERT wake {name}: {rec['streak']} failures in a row ({kind}) — events are not delivered")
            _alert_owner(name, box, _alert_text(name, kind, rec["streak"], note))
    _save_streaks(st)


def _flush_courier_alerts() -> None:
    """The end of a pass: a courier alert whose role had no worse alert in the pass goes out and is stamped."""
    pending = dict(_pending_courier)
    _pending_courier.clear()
    for name, (box, key, streak, note) in pending.items():
        if name in _alerted_in_pass:
            continue
        st = _streaks()
        rec = st.setdefault(key, {"streak": streak, "alerted": 0})
        rec["alerted"] = time.time()
        _save_streaks(st)
        log(f"ALERT wake {name}: {streak} failures in a row (courier) — the courier is at fault"
            + (f", {note}" if note else "") + "; the model messenger wakes it meanwhile")
        _alert_owner(name, box, _alert_text(name, "courier", streak, note))


def _alert_text(name: str, kind: str, streak: int, note: str) -> str:
    if kind == "courier":
        text = (f"🔁 {name}: the wake courier ({kind}) has failed {streak} in a row — the harness has probably changed what "
                "it sends or expects; the model messenger delivers the wakes meanwhile and costs tokens. "
                "`AIMOST_WAKE_COURIER=model` makes it the only path until the courier is fixed; details in dispatch.log.")
    else:
        text = (f"🔁 {name}: the dispatcher's wake ({kind}) has failed {streak} in a row — unread events "
                "are not delivered. Check the harness, the wake registry and the wake environment; details in dispatch.log.")
    return text + (f" {note[:1].upper()}{note[1:]}." if note else "")


def _alert_owner(name: str, box: inbox.Inbox, text: str) -> None:
    """The role's bot first (it needs a connection named by the role's last event); when it cannot speak or its post
    failed, the relay DM — an alert is never left only in the log."""
    sent = False
    via = _last_via(box)
    if via:
        try:
            r = subprocess.run(post_argv() + ["--via", via, "--channel", "dm", "--plain", text],
                               capture_output=True, timeout=30, env=dict(os.environ, AIMOST_ROLE=name))
            sent = r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            sent = False
    if not sent:
        try:
            sent = _dm_owner(text)
        except Exception:
            sent = False
    if not sent:
        log(f"wake {name}: the alert did not go out (the role's bot cannot speak and no relay bot answered)")


def _save_streaks(st: dict) -> None:
    d = paths.private_dir(paths.inbox_dir())
    try:
        tmp = d / "wake-failures.json.tmp"
        tmp.write_text(json.dumps(st), encoding="utf-8")
        tmp.replace(d / "wake-failures.json")
    except OSError:
        pass


def _mode(name: str) -> str:
    return inbox.mode_of(name)[0]


# ── one pass ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def pass_once() -> None:
    try:
        _pass_once()
    finally:
        _flush_courier_alerts()


def _pass_once() -> None:
    d = paths.inbox_dir()
    if not d.is_dir():
        return
    _reap()
    _alerted_in_pass.clear()
    agents = _session_list()
    from . import services
    if agents is None:
        pass   # the roles of that harness are left alone by their own `live` (None), the pass goes on for the rest
    elif agents or services.served():
        for fn in ("status_sync", "waiting_notify"):
            try:
                getattr(activity, fn)(agents)
            except Exception:
                pass
    wl, unknown, unreadable = _load_registry()
    served = services.served()
    for f in sorted(d.glob("*.jsonl")):
        name = f.stem
        try:
            box = inbox.Inbox(name)
        except inbox.InboxError:
            continue
        verify(box)
        n = box.count()
        if n <= 0:
            _wake_memo.pop(name, None)
            continue
        if name in served or name in unknown:   # a served role reads its own inbox; an unknown-field entry was told
            _skip(box, "served" if name in served else "unknown-fields")
            continue
        try:
            _one(box, n, agents, wl.get(name) or {"listed": False, "model": None, "cmd": None,
                                              "unreadable": unreadable})
        except Exception as e:   # one role's failure must not stop the pass for the others
            _role_bug(box, n, e)


def _session_list() -> Optional[list]:
    """The harness session list the bot status and the waiting reminder still read (until ``sessions()`` replaces it,
    group 6b): the discovered ``claude`` adapter's snapshot of the pass — the same list its ``live`` answers from, so
    a pass is one query. [] when that adapter has no list; None when it did not answer."""
    try:
        mod = adapters.load("claude")
        fn = getattr(mod, "agents", None)
        if not callable(fn):
            return []
        got = adapters.bounded(fn, wake_timeout(), "agents()")
        return got if isinstance(got, list) else None
    except (Exception, SystemExit):
        return None


def _default_adapter() -> str:
    """The adapter of an unlisted role and of an entry that names none. The one place that names it: group 6e makes it
    ``AIMOST_DEFAULT_ADAPTER``."""
    return "claude"


# Until group 6c gives the nudge to the adapter: the adapters whose live idle session the bridge itself nudges.
_BRIDGE_NUDGES = ("claude",)


def _role_bug(box: inbox.Inbox, n: int, e: Exception) -> None:
    """A bug while handling one role: one log line, a streak failure, and the wake floor stamped — so it is not repeated
    every 5-second pass (nor a DM sent before the failure repeated)."""
    name = box.name
    log(f"wake {name}: failed — {type(e).__name__}: {' '.join(str(e).split())[:200]}")
    try:
        w = _read(box.dir / f"{name}.woke")
        _write(box.dir / f"{name}.woke", int(w[0]) if w else 0, int(time.time()))
        wake_failed(name, "internal", box, n)
    except Exception:
        pass


def _hourly(p: Path) -> bool:
    """True (and stamps the file) when the note behind ``p`` was not made within the last hour."""
    try:
        if time.time() - p.stat().st_mtime < 3600:
            return False
    except OSError:
        pass
    p.touch()
    return True


def _peer_lines(box: inbox.Inbox) -> List[int]:
    """Line numbers of the unread local peer events: kind ``message`` (or none), no ``via`` (put on this machine by
    another session — a chat event carries the connection), not held."""
    return [i for i, e in box._visible()
            if e.get("kind", "message") == "message" and not e.get("via") and not e.get("held")]


def _cli_peer_wake(box: inbox.Inbox, peers: List[int], ask, source: str = "") -> None:
    """A `cli` session with unread local peer events: woken only when it is live and idle — never launched, resumed or
    reported as an orphan (a hand-started session that is closed is normal). ``ask(prev, now)`` is the role's adapter's
    ``live`` (``silent`` when it did not answer; the skip is already recorded)."""
    name = box.name
    w = _read(box.dir / f"{name}.woke")
    prev, last = (int(w[0]) if w else 0), (int(w[1]) if len(w) > 1 else 0)
    now = int(time.time())
    if now - last < _env_f("AIMOST_WAKE_MIN_S", 120) or max(peers) <= prev:
        return
    st = ask(prev, now)
    if st == "silent":
        return
    if st == "none":
        if _hourly(box.dir / f"{name}.cli-log"):
            log(f"{name}: cli, {len(peers)} unread peer message(s), no live session — leaving it alone")
        _skip(box, "cli-no-live", source=source)
        return
    if st == "waiting":
        _skip(box, "waiting")
        return
    if st == "busy":
        _skip(box, "busy")
        return
    _wake_idle(box, len(peers), name, prev, len(box._lines()), now, box.dir / f"{name}.woke")


def _one(box: inbox.Inbox, n: int, agents: Optional[list], entry: dict) -> None:
    name = box.name
    agents = agents or []   # for the mode label below only (group 6b); liveness is the adapter's
    # A live role (agentSetting in the transcript) or background session without a label is "chat": its hook labels
    # it on the first event, but an idle one never runs the hook until woken.
    mode, mode_source = inbox.mode_of(name)   # once per pass: each call reads the registry
    if mode == "cli" and not (box.dir / f"{name}.mode").exists():
        lv = live(agents, name)
        if lv:
            tp = transcript_of(str(lv[0].get("sessionId") or ""))
            role_session = False
            if tp:
                # transcripts grow to hundreds of MB: never read one whole (the service has a memory cap)
                role_session = connections.file_has(tp, '"agentSetting":"')
            if lv[0].get("kind") == "background" or role_session:
                inbox.set_mode(name, "chat", if_unset=True)
                log(f"{name}: live role or background session without a mode label — chat")
                mode, mode_source = "chat", "label"
    if mode == "cli":
        peers = _peer_lines(box)
        if peers:
            _cli_peer_wake(box, peers, lambda prev, now: _ask_live(box, n, entry, prev, now), mode_source)
            return
        cl = box.dir / f"{name}.cli-log"
        try:
            fresh = time.time() - cl.stat().st_mtime < 3600
        except OSError:
            fresh = False
        if not fresh:
            log(f"{name}: cli, {n} in the inbox — not waking")
            cl.touch()
        _skip(box, "mode-cli", source=mode_source)
        return
    total = len(box._lines())
    w = _read(box.dir / f"{name}.woke")
    prev, last, wmode = (int(w[0]) if w else 0), (int(w[1]) if len(w) > 1 else 0), (w[2] if len(w) > 2 else "")
    now = int(time.time())
    woke = box.dir / f"{name}.woke"
    if now - last < _env_f("AIMOST_WAKE_MIN_S", 120):
        return
    cmd = entry.get("argv")   # a black-box entry: its own command, no liveness, no adapter
    registered = bool(entry.get("listed"))   # an adapter entry of the registry
    aname = str(entry.get("adapter") or _default_adapter())
    mod = None
    if cmd is None:
        try:
            mod = adapters.load(aname)   # an unlisted role is a session of the default harness: the same lookup
        except adapters.AdapterError:
            mod = None   # `adapters.attempt` names it in the log and feeds the streak
    # a role of an adapter without liveness is treated closed
    has_live = mod is not None and adapters.has_live(mod)
    if cmd is not None or not has_live:
        st = "none"
    else:
        st = _adapter_live(box, n, mod, aname, prev, now)
    if st == "silent":
        return   # a harness whose liveness query is silent waits for the next pass; `_adapter_live` told it
    # an adapter that does not load cannot say whether it has liveness: only an explicit `off` is still honoured for it
    broken_off = registered and cmd is None and mod is None and entry.get("relaunch") == "off"
    relaunch = str(entry.get("relaunch") or "warn") if (registered and (has_live or broken_off)) else "on"
    if total <= prev:
        # the 15-minute resume floor is for harnesses that report their end; a fire-and-forget role is re-fired only per
        # batch of new events
        if not (cmd is None and registered and has_live and relaunch == "on" and st == "none"
                and (wmode != "resume" or now - last >= _env_f("AIMOST_RESUME_RETRY_S", 900))):
            return
    if st == "waiting" and cmd is None:
        _skip(box, "waiting")
        return
    if cmd is not None:
        env = dict(os.environ, AIMOST_WAKE_ROLE=name, AIMOST_WAKE_COUNT=str(n), AIMOST_WAKE_PROMPT=wake_prompt(name, n))
        rc = wake_run(name, [str(x) for x in cmd], cwd=os.path.expanduser("~"), timeout=60, env=env)
        if rc == 0:
            log(f"wake {name} ({n}) — own command")
            wake_ok(name, "cmd")
            _sent(box, "cmd", "cmd", 0)
            _write(woke, total, now)
            armed(box, "cmd")
        else:
            log(f"wake {name} — own command failed (code {rc}), retry on the next pass")
            wake_failed(name, "cmd", box, n)
            _sent(box, "cmd", "cmd", rc)
            _write(woke, prev, now)
        return
    if st != "none" and aname not in _BRIDGE_NUDGES:
        return   # a live session of a harness the bridge has no nudge for: its own hooks deliver
    if st == "busy":
        _skip(box, "busy")
        return
    if st == "idle":
        _wake_idle(box, n, name, prev, total, now, woke)
        return
    # nobody alive: launch through the entry's adapter as `relaunch` allows, or tell the owner
    if not registered:
        if entry.get("unreadable"):   # the registry's alert is the one signal; "not in the list" would be a wrong reason
            return
        orphan(box, n, "it is not in the wake list", _claude_hint(name))
        _write(woke, total, now, "orphan")
        return
    if (has_live or broken_off) and relaunch != "on":
        if relaunch == "off":   # the owner chose this silence: no DM, no hint asked, the log says so once an hour
            if _hourly(box.dir / f"{name}.relaunch-log"):
                log(f"{name}: closed, {n} in the inbox — relaunch is off for it, leaving it alone")
            _skip(box, "relaunch-off")
            return
        # warn: nothing launched, the owner told once per batch of new events (never by a timer)
        orphan(box, n, "its session is closed and the registry does not let the dispatcher resume it "
                       "(`relaunch` is not `on` for the entry; `aimost wake add " + name + " --relaunch on` lets it)",
               adapters.hint_of(mod, name), reason="relaunch-warn")
        _write(woke, total, now, "orphan")
        return
    plan = adapters.attempt(box, entry, n, adapters.owner_flags(_role_settings(name)), mod=mod)
    if plan.kind == "failed":   # logged and fed to the streak by `attempt`; retried on the next pass
        _skip(box, "adapter-error")
        _write(woke, prev, now)
        return
    if plan.kind == "nobody":
        orphan(box, n, "no session with this name exists", plan.hint)
        _write(woke, total, now, "orphan")
        return
    if plan.live:
        rc = wake_run(name, plan.argv, cwd=plan.cwd, timeout=wake_timeout())
        if rc == 0:
            log(f"wake {name} ({n}) — resume ({aname})")
            wake_ok(name, "resume")
        elif rc == 124:   # a launch that never returns (no `--bg`): the adapter's defect, not the harness's
            log(f"wake {name} — resume ({aname}) timed out after {wake_timeout():g} s, the command did not return")
            wake_failed(name, adapters.KIND, box, n)
        else:
            log(f"wake {name} — resume ({aname}) failed")
            wake_failed(name, "resume", box, n)
        _sent(box, "resume", aname, rc)
        _write(woke, total, now, "resume")
        armed(box, "resume")
        return
    # fire-and-forget: started, not awaited — the cursor verdict (`verify`) is the whole proof
    rc = wake_detached(name, plan.argv, plan.cwd)
    _sent(box, "launch", aname, rc)
    if rc in (0, 124):   # 124: the hand-off did not answer and the unit may be queued — never launched twice
        log(f"wake {name} ({n}) — {aname} launched detached" + (" (the hand-off did not answer in time)" if rc else ""))
        _write(woke, total, now, "launch")
        armed(box, f"adapter:{aname}")
    else:
        log(f"wake {name} — {aname} launch failed to start, retry on the next pass")
        wake_failed(name, adapters.KIND, box, n)
        _write(woke, prev, now)


def _role_settings(name: str) -> str:
    """The ``--settings`` file the owner's resolver (``AIMOST_WAKE_SETTINGS``) names for a role, or empty — for the launches
    that talk to a provider (the model messenger and the closed-session ones), never for the courier."""
    if not os.environ.get("AIMOST_WAKE_SETTINGS"):
        return ""
    try:
        r = subprocess.run(shlex.split(os.environ["AIMOST_WAKE_SETTINGS"]) + [name], capture_output=True,
                           text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _wake_idle(box: inbox.Inbox, n: int, name: str, prev: int, total: int, now: int, woke: Path) -> None:
    """The message to a live idle session: by the courier, and by the model messenger only when the owner chose it
    (``AIMOST_WAKE_COURIER=model``) or the courier itself is at fault (the harness changed what it sends or expects)."""
    if os.environ.get("AIMOST_WAKE_COURIER") != "model":
        res = _courier_wake(box, n, name)
        if res == "ok":
            wake_ok(name, "-p")
            wake_ok(name, "courier")
            _sent(box, "message", "claude", 0)
            log(f"wake {name} ({n}) — message")
            _write(woke, total, now)
            armed(box, "message")
            return
        if res != "fault":   # the target refused: a model would meet the same refusal and spend tokens
            log(f"wake {name} ({n}) — claude -p failed ({res}), retry on the next pass")
            wake_failed(name, "-p", box, n)
            _sent(box, "message", "claude", result="failed")
            _write(woke, prev, now)
            return
        log(f"wake {name} ({n}) — the courier is at fault, woken by the model messenger instead")
    model = os.environ.get("AIMOST_WAKE_MODEL", "haiku")
    prompt = (f"Load tools via ToolSearch 'select:SendMessage,ListAgents'. Send exactly one SendMessage to the local "
              f"session named '{name}' with text: '{turn_origin.WAKE_PREFIX} {name}: {n} new in inbox — /inbox'. "
              "Reply only 'done' or the error.")
    # the messenger must live where the role's sessions live — on another provider it wakes the subscription, not the role
    argv = [claude_bin(), "-p"] + shlex.split(os.environ.get("AIMOST_WAKE_ARGS", "")) + \
        ["--model", model, "--permission-mode", "bypassPermissions"]
    settings = _role_settings(name)
    if settings:
        argv += ["--settings", settings]
    argv.append(prompt)
    rc = wake_run(name, argv, cwd=_wake_dir(), timeout=120)
    if rc != 0:
        log(f"wake {name} ({n}) — claude -p failed, retry on the next pass")
        wake_failed(name, "-p", box, n)
        _sent(box, "message", "claude", rc)
        _write(woke, prev, now)
        return
    wake_ok(name, "-p")
    _sent(box, "message", "claude", 0)
    log(f"wake {name} ({n}) — message")
    _write(woke, total, now)
    armed(box, "message")


_ver: dict = {"read": False, "current": None}


def _forget_version() -> None:
    """A dispatcher start, for the version guard: the installed version is read again at the next courier wake."""
    _ver.update(read=False, current=None)


def _courier_file() -> Path:
    return paths.private_dir(paths.state_dir() / "wake") / "courier.json"


def _claude_version() -> Optional[str]:
    """``claude --version``, bounded; None when it did not answer (never fatal)."""
    try:
        r = subprocess.run([claude_bin(), "--version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = r.stdout.strip()
    return " ".join(out.split())[:80] if r.returncode == 0 and out else None


def _version_change(force: bool = False) -> Optional[Tuple[str, str]]:
    """(the version the courier was verified under, the installed one) when they differ — logged once for that change
    (remembered in the record, so a restart does not repeat it); None when equal, unrecorded or unreadable. The
    installed version is read once per dispatcher start, and again on ``force`` (after a courier failure)."""
    if force or not _ver["read"]:
        _ver["read"] = True
        _ver["current"] = _claude_version()
    cur = _ver["current"]
    rec = _read_json(_courier_file())
    old = rec.get("version")
    if not cur or not isinstance(old, str) or cur == old:
        return None
    if rec.get("noticed") != cur:
        log(f"claude changed from {old} to {cur}; the courier is unverified")
        rec["noticed"] = cur
        _write_json(_courier_file(), rec)
    return old, cur


def _record_version() -> None:
    """A courier wake succeeded under the installed version: that is the version it is verified against."""
    cur = _ver["current"]
    if cur and _read_json(_courier_file()).get("version") != cur:
        _write_json(_courier_file(), {"version": cur, "verified": int(time.time())})


def _wake_dir() -> str:
    return paths.private_dir(paths.state_dir() / "wake").as_posix()


def _courier_wake(box: inbox.Inbox, n: int, name: str) -> str:
    """One wake through the courier: ``ok``; the tool result of a refusal (the target is at fault — a missing session);
    or ``fault`` (the courier is — no verdict, a protocol verdict, a launch that never reached it), already counted as
    a failure of kind ``courier``. The outcome is the courier's verdict, never the exit code of ``claude -p``."""
    wid = wakecourier.new_wake_id()
    _version_change()
    try:
        wakecourier.start()
        argv = wakecourier.launch_argv(claude_bin(), wid, name,
                                       f"{turn_origin.WAKE_PREFIX} {name}: {n} new in inbox — /inbox")
        rc = wake_run(name, argv, cwd=_wake_dir(), timeout=wake_timeout(), env=wakecourier.launch_env(os.environ))
        v = wakecourier.take(wid)
    except OSError as e:
        rc, v = 127, None
        why = f"the courier did not start ({e})"
    else:
        why = ""
    if v is not None and v[0] == "ok":
        _record_version()
        return "ok"
    if v is not None and v[0] == "target":
        wake_ok(name, "courier")   # the courier did its whole turn; the refusal is the target's
        return v[1] or "no detail"
    if not why:
        why = f"protocol: {v[1]}" if v is not None else \
            (f"claude -p timed out after {wake_timeout():g} s" if rc == 124 else f"no verdict, claude -p exit {rc}")
    chg = _version_change(force=True)
    note = f"after the claude change {chg[0]} → {chg[1]}" if chg else ""
    log(f"wake {name} — courier fault: {why}" + (f" ({note})" if note else ""))
    wake_failed(name, "courier", box, n, note=note)
    return "fault"


def _ask_live(box: inbox.Inbox, n: int, entry: dict, prev: int, now: int) -> str:
    """The liveness of a role by its entry's adapter (the default adapter for an unlisted role): ``none`` for a role
    that has no way to say, else `_adapter_live`'s answer."""
    aname = str(entry.get("adapter") or _default_adapter())
    if entry.get("argv") is not None:
        return "none"
    try:
        mod = adapters.load(aname)
    except adapters.AdapterError:
        return "none"
    if not adapters.has_live(mod):
        return "none"
    st = _adapter_live(box, n, mod, aname, prev, now)
    if st not in ("none", "silent") and aname not in _BRIDGE_NUDGES:
        return "silent"   # no nudge of the bridge for that harness: its own hooks deliver
    return st


def _adapter_live(box: inbox.Inbox, n: int, mod, aname: str, prev: int, now: int) -> str:
    """An adapter's ``live()``, bounded and never fatal: its answer, or ``silent`` — a raise or a hang is
    logged in one line and counted as an ``adapter`` failure of this role (other roles go on), no answer is logged
    hourly and counts nothing."""
    name = box.name
    try:
        st = adapters.bounded(mod.live, wake_timeout(), "live()", name)
    except (Exception, SystemExit) as e:
        why = str(e) if isinstance(e, adapters.AdapterError) else \
            f"live() raised {type(e).__name__}: {' '.join(str(e).split())[:200]}"
        log(f"wake {name} — adapter {aname!r} {why}, the role is not woken")
        _skip(box, "adapter-error")
        wake_failed(name, adapters.KIND, box, n)
        _write(box.dir / f"{name}.woke", prev, now)   # the wake floor spaces the repeats
        return "silent"
    if st not in ("none", "idle", "busy", "waiting"):
        if _hourly(box.dir / f"{name}.live-log"):
            log(f"wake {name} — adapter {aname!r} live() did not answer, the role is left alone")
        _skip(box, "silent")
        return "silent"
    return st


def _claude_hint(name: str) -> Optional[str]:
    try:
        return adapters.hint_of(adapters.load("claude"), name)
    except adapters.AdapterError:
        return None


def serve() -> None:
    every = _env_f("AIMOST_DISPATCH_EVERY_S", 5)
    while True:
        try:
            pass_once()
        except Exception as e:  # one bad pass must not stop the service
            try:
                log(f"pass failed: {type(e).__name__}: {e}")
            except OSError:
                pass
        time.sleep(every)
