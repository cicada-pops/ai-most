"""Creating and retiring role bots (status spec, "One bot per role"; "Bots for other people are created by a chat
admin"; "The owner retires a role's bot").

Works over REST with a token of a user allowed to create bots (a system admin, or a user granted bot creation):
``AIMOST_ADMIN_TOKEN`` or the file ``<config>/admin/<connection>`` (0600). Nothing runs on the chat server itself.

Bot name: a person's bot is ``<prefix>-<role>`` where the prefix is ``OWNER`` of the connection, ``--owner``'s login or
``--prefix``; a role already starting with ``<prefix>-`` is not prefixed twice; ``--shared`` — no prefix.

Own bot: the token goes to ``<config>/bots/<connection>/<role>`` (0600, never printed) and the role is added to the
connection's ``SESSIONS``. Someone else's bot (``--owner``): the bot is assigned to that person and no token is issued
here — the owner takes one with ``/bot-token <bot>`` (commands spec); the admin's own connection is untouched.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from . import askstore, paths
from .connections import Connection
from .mattermost import HTTPError

ROLE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")
LOGIN_RE = re.compile(r"^[a-z0-9._-]{2,60}$")
PREFIX_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,30}$")

Api = Callable[..., object]


class Refused(Exception):
    """The bot is not created; ``code`` is the exit code (see ``cli_bot``)."""

    def __init__(self, code: int, msg: str):
        super().__init__(msg)
        self.code = code


def admin_token(conn: Connection) -> Optional[str]:
    if os.environ.get("AIMOST_ADMIN_TOKEN"):
        return os.environ["AIMOST_ADMIN_TOKEN"]
    try:
        return (paths.config_dir() / "admin" / conn["NAME"]).read_text().strip() or None
    except OSError:
        return None


def token_path(conn: Connection, role: str) -> Path:
    return paths.config_dir() / "bots" / conn["NAME"] / role


def bot_name(conn: Connection, role: str, shared: bool = False, owner: str = "", prefix: str = "") -> str:
    if not ROLE_RE.match(role):
        raise Refused(2, f"bad role name {role!r}")
    if shared:
        if owner:
            raise Refused(2, "--owner and --shared do not go together")
        return role
    if owner and not LOGIN_RE.match(owner):
        raise Refused(2, f"bad login {owner!r}")
    if prefix and not PREFIX_RE.match(prefix):
        raise Refused(2, f"bad prefix {prefix!r}")
    pre = prefix or owner or conn.get("OWNER", "")
    if not pre:
        raise Refused(2, f"connection {conn['NAME']} has no OWNER — nothing to build the bot name from")
    return role if role.startswith(pre + "-") else f"{pre}-{role}"


def _get(api: Api, path: str) -> Optional[dict]:
    try:
        return api("GET", path)
    except HTTPError as e:
        if e.code == 404:
            return None
        raise


def write_secret(p: Path, value: str) -> None:
    paths.private_dir(p.parent)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix="." + p.name + ".")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(value)
        os.replace(tmp, p)
    except BaseException:
        os.unlink(tmp)
        raise


def admit_session(conn_file: Path, role: str) -> bool:
    """Add the role to SESSIONS of a connection file; False when it is already there."""
    lines = conn_file.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("SESSIONS="):
            cur = [x.strip() for x in line.split("=", 1)[1].split(",") if x.strip()]
            if role in cur:
                return False
            lines[i] = "SESSIONS=" + ",".join(cur + [role])
            break
    else:
        lines.append("SESSIONS=" + role)
    conn_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


def unadmit_session(conn_file: Path, role: str) -> bool:
    """Remove the role from SESSIONS of a connection file; False when it was not there."""
    lines = conn_file.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("SESSIONS="):
            cur = [x.strip() for x in line.split("=", 1)[1].split(",") if x.strip()]
            if role not in cur:
                return False
            lines[i] = "SESSIONS=" + ",".join(x for x in cur if x != role)
            break
    else:
        return False
    conn_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


def restart_bridge() -> None:
    """The bridge rereads bots on start. A missing unit is fine (try-restart)."""
    if os.environ.get("AIMOST_NO_RESTART"):
        return
    try:
        subprocess.run([os.environ.get("AIMOST_SYSTEMCTL", "systemctl"), "--user", "try-restart", "aimost-link.service"],
                       capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        pass


def add(conn: Connection, api: Api, role: str, desc: str, shared: bool = False, owner: str = "", prefix: str = "",
        channels: List[str] = ()) -> str:
    """Create (or bring back) the role's bot; returns a one-line outcome. Raises Refused."""
    if not desc.strip():
        raise Refused(2, 'need --desc "<what the agent does, what to bring to it>" — the bot profile and the directory row')
    name = bot_name(conn, role, shared, owner, prefix)
    if not owner and token_path(conn, role).exists():
        raise Refused(1, f"{role} already has a bot ({token_path(conn, role)}) — nothing done")

    owner_id = ""
    if owner:
        u = _get(api, f"/users/username/{owner}")
        if not u:
            raise Refused(6, f"--owner {owner}: no such user in the chat")
        if u.get("is_bot"):
            raise Refused(6, f"--owner {owner} is a bot; a bot's owner is a person (else /bot-token would hand the token to an agent)")
        owner_id = u["id"]

    u = _get(api, f"/users/username/{name}")
    if u and not u.get("is_bot"):
        raise Refused(4, f"@{name} is taken by a person's account — a person's login is never turned into a bot; "
                         "choose another name (--prefix)")
    if u:
        b = api("GET", f"/bots/{u['id']}?include_deleted=true")
        if owner and b.get("owner_id") != owner_id:
            raise Refused(7, f"@{name} exists and its owner is not {owner}: ownership is not moved silently")
        api("POST", f"/bots/{u['id']}/enable")
        api("PUT", f"/bots/{u['id']}", {"username": name, "display_name": name, "description": desc})
        bot_id = u["id"]
    else:
        bot_id = api("POST", "/bots", {"username": name, "display_name": name, "description": desc})["user_id"]

    team = api("GET", f"/teams/name/{conn['TEAM']}")
    try:
        api("POST", f"/teams/{team['id']}/members", {"team_id": team["id"], "user_id": bot_id})
    except HTTPError as e:
        raise Refused(5, f"team {conn['TEAM']} did not take @{name}: {_reason(e)} "
                         "(the bot account exists; a retry after the fix is safe)")
    for c in channels:
        ch = api("GET", f"/teams/{team['id']}/channels/name/{c}")
        api("POST", f"/channels/{ch['id']}/members", {"user_id": bot_id})

    if owner:
        api("POST", f"/bots/{bot_id}/assign/{owner_id}")
        return (f"{role} → @{name}, owner {owner}; they take the token themselves: /bot-token {name} "
                "(any channel, the answer is visible only to them). Your connection is untouched")

    tok = api("POST", f"/users/{bot_id}/tokens", {"description": f"aimost {role}"}).get("token")
    if not tok:
        raise Refused(3, "no token received")
    write_secret(token_path(conn, role), tok)
    admit_session(paths.config_dir() / "connections" / f"{conn['NAME']}.env", role)
    restart_bridge()
    return f"{role} → @{name} (connection {conn['NAME']}, token {token_path(conn, role)})"


def _live_tokens(api: Api, uid: str) -> List[str]:
    """The bot's live tokens: the server does not revoke them when the bot is disabled."""
    out, page = [], 0
    while page < 20:
        chunk = api("GET", f"/users/{uid}/tokens?page={page}&per_page=200") or []
        if not chunk:
            break
        out += [t["id"] for t in chunk if t.get("is_active", True)]
        page += 1
    return out


def forget(conn: Connection, role: str):
    """Local half of retiring a bot: the token file gone, the role out of SESSIONS, the bridge restarted.
    Safe twice. Returns (the token file was removed, the role left SESSIONS)."""
    tok = token_path(conn, role)
    removed = tok.is_file()
    if removed:
        tok.unlink()
    unadmitted = unadmit_session(paths.config_dir() / "connections" / f"{conn['NAME']}.env", role)
    restart_bridge()
    return removed, unadmitted


def rm(conn: Connection, api: Api, role: str, shared: bool = False, prefix: str = "") -> str:
    """Retire the role's own bot: revoke its live tokens, disable the bot (Mattermost 12 has no delete over REST —
    disable is the server's delete; the account and its posts stay), clean the local state. Raises Refused."""
    name = bot_name(conn, role, shared, "", prefix)
    owner_login = conn.get("OWNER", "")
    if not owner_login:
        raise Refused(2, f"connection {conn['NAME']} has no OWNER — cannot tell whose bot @{name} is")
    flags = (" --shared" if shared else "") + (f" --prefix {prefix}" if prefix else "")

    u = _get(api, f"/users/username/{name}")
    if not u:
        # the chat does not list this name — nothing to retire; the local state is still cleaned
        removed, unadmitted = forget(conn, role)
        out = (f"{role} → @{name}: the bot is not in the chat (retired or never was), " +
               ("token file removed" if removed else "no token file") + ", " +
               ("left SESSIONS" if unadmitted else "not in SESSIONS"))
        return out + _local_copies_note(role, flags, removed, unadmitted)
    if not u.get("is_bot"):
        raise Refused(4, f"@{name} is a person's account — a person is never retired here")
    me = api("GET", "/users/me") or {}
    ou = _get(api, f"/users/username/{owner_login}")
    allowed = {me.get("id")} | ({ou["id"]} if ou else set())
    b = api("GET", f"/bots/{u['id']}?include_deleted=true")
    if b.get("owner_id") not in allowed:
        raise Refused(7, f"@{name}'s owner is neither {owner_login} nor the holder of the admin token — "
                         "not retiring someone else's bot")
    retired = bool(b.get("delete_at"))
    toks = _live_tokens(api, u["id"])
    for tid in toks:
        api("POST", "/users/tokens/revoke", {"token_id": tid})
    if _live_tokens(api, u["id"]):
        raise Refused(3, "the chat did not revoke the bot's tokens — the bot is not retired")
    if not retired:
        api("POST", f"/bots/{u['id']}/disable")
        if not (api("GET", f"/bots/{u['id']}?include_deleted=true") or {}).get("delete_at"):
            raise Refused(3, "the chat did not disable the bot")
    removed, unadmitted = forget(conn, role)
    out = (f"{role} → @{name}: " + ("already retired" if retired else "retired") +
           f" ({len(toks)} token(s) revoked; the account and its posts stay), " +
           ("token file removed" if removed else "no token file") + ", " +
           ("left SESSIONS" if unadmitted else "not in SESSIONS"))
    return out + _local_copies_note(role, flags, removed, unadmitted)


def _local_copies_note(role: str, flags: str, removed: bool, unadmitted: bool) -> str:
    """A retire run where the owner's files are not (the chat server host, the edge container) cleaned nothing there:
    name the copies that stay behind — a revoked token file left on the owner's machine makes their bridge warn and
    skip the role (the 01.12 outage)."""
    if removed or unadmitted:
        return ""
    return (f" — nothing to clean on this machine; the owner's own copies stay on it: token file and SESSIONS line. "
            f"Remove them there: `aimost bot rm {role}{flags} --forget`")


def _reason(e: HTTPError) -> str:
    try:
        import json
        return json.loads(e.read() or b"{}").get("message") or str(e)
    except Exception:
        return str(e)


# ── rename (status spec: "The owner renames a role's bot in place") ──────────────────────────────────────────────────
RESERVED_LOGINS = ("all", "channel", "matterbot", "system")
_LOGIN_RULE = re.compile(r"^[a-z0-9._-]{1,64}$")


def rename_names(conn: Connection, old: str, new: str, shared: bool = False, prefix: str = "") -> Tuple[str, str]:
    """Both bot logins, built by the rule of ``add`` (the new one keeps the old one's prefix); Refused(2) for a name
    outside the role rule, a login outside the server's username rule (probed on Mattermost 12.1: lower case, a dot never
    leads, trails or doubles), or the same name."""
    ol = bot_name(conn, old, shared, "", prefix)
    nl = bot_name(conn, new, shared, "", prefix)
    if old == new or ol == nl:
        raise Refused(2, f"the new name is the old one ({old}) — nothing to rename")
    if (not _LOGIN_RULE.match(nl) or nl in RESERVED_LOGINS or nl.startswith(".") or nl.endswith(".") or ".." in nl):
        raise Refused(2, f"@{nl} is outside the chat's username rule: 1 to 64 of a-z0-9._-, no dot at an end or doubled, "
                         f"not {', '.join(RESERVED_LOGINS)}")
    return ol, nl


def _record(old: str, new: str) -> Optional[dict]:
    """The unfinished rename of ``old`` → ``new`` (written by the local half, see ``rename_local``), if any."""
    try:
        r = json.loads((paths.state_dir() / "rename" / f"{old}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return r if isinstance(r, dict) and r.get("new") == new else None


def _local_files(conn: Connection, role: str) -> List[Tuple[str, Path]]:
    """What a role keeps on this machine, in the order of the spec's local half."""
    ib, mk, st = paths.inbox_dir(), paths.marks_dir(), paths.state_dir()
    out = [("token file", token_path(conn, role))]
    out += [(f"inbox .{e}" if e != "jsonl" else "inbox log", ib / f"{role}.{e}")
            for e in ("jsonl", "cursor", "mode", "mute", "follow", "held")]
    out += [(f"mark .{e}", mk / f"{role}.{e}") for e in ("chat", "peer", "owner-words", "owner-at")]
    out += [("confirmation records", mk / role),
            ("activity", st / "activity" / f"{role}.json"), ("hours", st / "hours" / f"{role}.json"),
            ("asks", askstore.asks_dir() / f"{role}.jsonl"),
            ("bridge cursor", paths.link_state_dir() / f"{conn['NAME']}.{role}.json")]
    return out


def _sessions_has(conn: Connection, role: str) -> bool:
    try:
        lines = (paths.config_dir() / "connections" / f"{conn['NAME']}.env").read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for line in lines:
        if line.strip().startswith("SESSIONS="):
            return role in [x.strip() for x in line.split("=", 1)[1].split(",")]
    return False


def local_state(conn: Connection, role: str) -> List[Tuple[str, bool]]:
    """(item, present) for every local item of the role — the plan and the "is anything here" test."""
    out = [(label, p.exists()) for label, p in _local_files(conn, role)[:1]]
    out.append(("connection file entries (SESSIONS)", _sessions_has(conn, role)))
    out.append(("wake registry entry", False))      # read through `aimost wake` by the local half
    out += [(label, p.exists()) for label, p in _local_files(conn, role)[1:]]
    return out


def _live_refusal(old: str, new: str) -> None:
    """Exit 8: a live session named either way, an active ``services`` unit of the role, or a view that does not answer."""
    from . import dispatch, services
    agents = dispatch.agents_list()
    if agents is None:
        raise Refused(8, "`claude agents --json` does not answer — cannot tell whether a session of the role is live; "
                         "end it, then retry")
    for r in (old, new):
        if dispatch.live(agents, r):
            raise Refused(8, f"a session named {r} is live — end it first: its hooks would recreate files under the old name")
    for r, (mgr, unit) in services.served().items():
        if r in (old, new) and services.active(mgr, unit):
            raise Refused(8, f"the service {unit} of {r} is active — stop it first")


def _collision(conn: Connection, old: str, new: str) -> None:
    if _record(old, new):
        return
    held = [label for label, p in _local_files(conn, new) if p.exists()]
    if _sessions_has(conn, new):
        held.append("SESSIONS entry")
    if held:
        raise Refused(9, f"local state under the new name {new} that no unfinished rename explains: " + ", ".join(held))


def _taken_by(api: Api, login: str) -> Optional[str]:
    u = _get(api, f"/users/username/{login}")
    if not u:
        return None
    return ("a bot" if u.get("is_bot") else "a person") + (" (deactivated or disabled)" if u.get("delete_at") else "")


def _server_checks(conn: Connection, api: Api, old: str, new: str, ol: str) -> dict:
    """The checks that read the server; Refused(4, 7, 9, 10). Reads only."""
    u = _get(api, f"/users/username/{ol}")
    resumable = _record(old, new) is not None
    if not u:
        if resumable:
            return {"id": "", "bot": {}, "resume": True}
        raise Refused(10, f"@{ol} is not in the chat — no bot to rename")
    if not u.get("is_bot"):
        raise Refused(4, f"@{ol} is a person's account — a person is never renamed here")
    owner_login = conn.get("OWNER", "")
    me = api("GET", "/users/me") or {}
    ou = _get(api, f"/users/username/{owner_login}") if owner_login else None
    allowed = {me.get("id")} | ({ou["id"]} if ou else set())
    b = api("GET", f"/bots/{u['id']}?include_deleted=true") or {}
    if b.get("owner_id") not in allowed:
        raise Refused(7, f"@{ol}'s owner is neither {owner_login or 'the connection OWNER'} nor the holder of the admin "
                         "token — not renaming someone else's bot")
    if b.get("delete_at") and not resumable:
        raise Refused(10, f"@{ol} is disabled — enable it first (`aimost bot add <role> --enable`)")
    return {"id": u["id"], "bot": b, "resume": resumable}


def _open_counts(conn: Connection, role: str) -> Tuple[int, int]:
    asks = len(askstore.open_asks(role))
    conf = 0
    d = paths.marks_dir() / role
    for f in (sorted(d.glob("*.json")) if d.is_dir() else []):
        try:
            if not json.loads(f.read_text(encoding="utf-8")).get("used"):
                conf += 1
        except (OSError, ValueError):
            pass
    return asks, conf


def _word_lines(p: Path, role: str) -> List[str]:
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rx = re.compile(r"(?<![\w-])" + re.escape(role) + r"(?![\w-])")
    return [f"{p}:{i}: {ln.strip()}" for i, ln in enumerate(lines, 1) if not ln.strip().startswith("#") and rx.search(ln)]


def rename_residue(conn: Connection, old: str, new: str, ol: str, nl: str, here: bool,
                   description: str = "", flags: str = "") -> List[str]:
    """What the CLI does not change — each with its exact command."""
    out = [f"give the role's session the new name: `/rename {new}` in the resumed session, or start it with `claude -n {new}`"
           " (a launcher that sets AIMOST_ROLE or a name — edit it)"]
    cfg = paths.config_dir()
    for p in (cfg / "connections" / f"{conn['NAME']}.routes", cfg / "services"):
        for ln in _word_lines(p, old):
            out.append(f"line naming the role, change `{old}` to `{new}`: {ln}")
    env = cfg / "connections" / f"{conn['NAME']}.env"
    pats = []
    try:
        for ln in env.read_text(encoding="utf-8").splitlines():
            k, _, v = ln.partition("=")
            if k.strip() in ("EXCLUDE", "RELAY", "CO_OWNERS", "CONFIRMERS", "HOURS", "CHANNEL_OWNERS", "BOT_SHARED",
                             "THREAD_ROUTE") and any(c in v for c in "*?["):
                pats.append(k.strip())
    except OSError:
        pass
    if pats:
        out.append("pattern entries of the connection file are not rewritten — check whether they still match: "
                   + ", ".join(pats))
    out.append("the bot's description" + (f" names the old role `{old}` — rewrite it" if old in description else
                                           f" — if it names the old role `{old}`, rewrite it"))
    out.append(f"the edge's settings that name the old login `{ol}` (EDGE_CHANNEL_OWNERS, EDGE_ADMIN_REQUESTER) — "
               "for the edge's admin")
    out.append("`aimost agents publish` — the directory shows the new login from its next publication")
    if not here:
        out.append(f"nothing of the role is on this machine: on the owner's machine run "
                   f"`aimost bot rename {old} {new}{flags} --local --apply`")
    return out


def rename_local(conn: Connection, old: str, new: str, apply: bool = False) -> List[Tuple[str, str]]:
    """The local half: ``(item, state)`` in the order of the spec. Without ``apply`` the state is "will move" / "not
    there" and nothing is touched. With it, the token file and the SESSIONS entry move here; everything else the spec
    names (units stopped, the rest of the connection file, wake entry, inbox, marks, state files, the rename record,
    resume) is the work of the local-half group and reported as such — never as "moved"."""
    out: List[Tuple[str, str]] = []
    for label, present in local_state(conn, old):
        if not apply:
            out.append((label, "will move" if present else "not there"))
        elif label == "token file":
            src, dst = token_path(conn, old), token_path(conn, new)
            if src.exists():
                os.rename(str(src), str(dst))
            out.append((label, "moved" if present else "not there"))
        elif label.startswith("connection file"):
            moved = False
            if present:
                moved = _rename_session(paths.config_dir() / "connections" / f"{conn['NAME']}.env", old, new)
            out.append((label, "moved" if moved else "not there"))
        else:
            out.append((label, "not moved by this build" if present else "not there"))
    if apply:
        restart_bridge()
    return out


def _rename_session(conn_file: Path, old: str, new: str) -> bool:
    """``old`` → ``new`` in SESSIONS, in place and in position; False when it was not there."""
    lines = conn_file.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("SESSIONS="):
            cur = [x.strip() for x in line.split("=", 1)[1].split(",") if x.strip()]
            if old not in cur:
                return False
            lines[i] = "SESSIONS=" + ",".join(new if x == old else x for x in cur if x != new or x == old)
            conn_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return True
    return False


def _me(conn: Connection, token: str) -> str:
    from . import mattermost
    return mattermost.api(conn, "GET", "/users/me", token=token)["username"]


def _own_token(conn: Connection, old: str, new: str) -> Optional[str]:
    for r in (old, new):
        p = token_path(conn, r)
        if p.is_file() and p.read_text().strip():
            return p.read_text().strip()
    return None


def _render_items(items: List[Tuple[str, str]]) -> List[str]:
    return [f"  {label}: {state}" for label, state in items]


def rename(conn: Connection, api: Optional[Api], old: str, new: str, shared: bool = False, prefix: str = "",
           apply: bool = False, local: bool = False) -> str:
    """Plan (no ``apply``: nothing written, nothing sent) or do a rename; returns the text to print. Raises Refused.
    ``api`` is a token that may read the server (the admin's, with ``apply`` also write); with ``local`` it is not used —
    the role's own token proves the server half."""
    ol, nl = rename_names(conn, old, new, shared, prefix)
    info: dict = {"id": "", "bot": {}, "resume": False}
    if api is not None and not local:
        info = _server_checks(conn, api, old, new, ol)
    _live_refusal(old, new)
    taken = _taken_by(api, nl) if (api is not None and not local and not info["resume"]) else None
    if taken:
        raise Refused(9, f"@{nl} is already held by {taken} — choose another name")
    _collision(conn, old, new)

    here = any(present for _, present in local_state(conn, old))
    desc = (info["bot"] or {}).get("description") or ""
    flags = (" --shared" if shared else "") + (f" --prefix {prefix}" if prefix else "")
    resid = rename_residue(conn, old, new, ol, nl, here, desc, flags)
    if not apply:
        asks, conf = _open_counts(conn, old)
        out = [f"plan: @{ol} → @{nl} (role {old} → {new}); nothing is written and nothing is sent",
               ("server: the bot is patched in place — same id, tokens, posts, channels, owner"
                if not local else "server: not touched (--local)")]
        if not local and api is None:
            out[-1] += " (not asked: no token to read with)"
        out += ["local items:"] + _render_items(rename_local(conn, old, new, False))
        out.append(f"open questions: {asks}, unconsumed confirmations: {conf}" +
                   (" — answers to them go to the old name, settle them first" if asks or conf else ""))
        out += ["residue:"] + [f"  - {r}" for r in resid]
        out.append("run it with --apply")
        return "\n".join(out)

    if local:
        tok = _own_token(conn, old, new)
        if tok is None:
            return (f"{old}: no token file on this machine — nothing to move here; on the owner's machine run "
                    f"`aimost bot rename {old} {new}{flags} --local --apply`")
        try:
            me = _me(conn, tok)
        except HTTPError as e:
            raise Refused(3, f"the role's own token does not answer ({e.code}) — the server half is not proven; "
                             "the local state stays")
        except OSError as e:
            raise Refused(3, f"the chat cannot be asked ({type(e).__name__}) — the local state stays")
        if me != nl:
            raise Refused(3, f"the role's own token still answers @{me}, not @{nl} — the server half is not done "
                             "(wait for the press); the local state stays")
        items = rename_local(conn, old, new, True)
        return "\n".join([f"{old} → {new}: the chat answers @{nl}; local half"] + _render_items(items) +
                          ["residue:"] + [f"  - {r}" for r in resid])

    # the server half, with the admin token
    if not info["resume"]:
        body = {"username": nl}
        if (info["bot"].get("display_name") or "") == ol:
            body["display_name"] = nl
        try:
            api("PUT", f"/bots/{info['id']}", body)
        except HTTPError:
            pass      # a 400 can have written (the server lower-cases): only the read-back decides
        if (api("GET", f"/users/{info['id']}") or {}).get("username") != nl or _get(api, f"/users/username/{ol}"):
            raise Refused(3, f"the chat did not rename @{ol} to @{nl} (read back: not done) — nothing local moved")
    items = rename_local(conn, old, new, True)
    line = f"{old} → {new}: @{ol} is now @{nl}" + (", same id" if info["id"] else "") + "; local half"
    tok = _own_token(conn, old, new)
    check = ""
    if tok:
        try:
            check = f"checked: the role's token answers @{_me(conn, tok)}"
        except (HTTPError, OSError) as e:
            check = f"the role's token does not answer: {e}"
    return "\n".join([line] + _render_items(items) + ([check] if check else []) +
                     ["residue:"] + [f"  - {r}" for r in resid])
