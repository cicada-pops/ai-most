"""``aimost hook <name> [--harness <harness>]`` — hook bodies for Claude Code and Codex: the hook JSON on stdin, the
answer on stdout (and stderr with the exit code the adapter's ``refuse`` names, 2 for Codex). ``--harness`` names the
bundled adapter whose facts the guards read; without it a ``turn_id`` in the input means Codex. See ``aimost.hooks``."""

from __future__ import annotations

import sys
from typing import List, Optional, Tuple

from . import hooks


def _parse(argv: List[str]) -> Optional[Tuple[str, Optional[str]]]:
    """(hook name, harness or None), or None when the arguments are not ``<name> [--harness <name>]``."""
    rest, harness, name = list(argv), None, None
    while rest:
        a = rest.pop(0)
        if a == "--harness":
            if not rest or rest[0].startswith("-") or harness is not None:
                return None
            harness = rest.pop(0)
        elif a.startswith("--harness="):
            if not a[10:] or harness is not None:
                return None
            harness = a[10:]
        elif name is None and not a.startswith("-"):
            name = a
        else:
            return None
    return (name, harness) if name in hooks.HOOKS else None


def main(argv: List[str]) -> int:
    parsed = _parse(argv)
    if parsed is None:
        print(f"usage: aimost hook {'|'.join(hooks.HOOKS)} [--harness <name>] < hook-input.json", file=sys.stderr)
        return 2 if argv[:1] not in (["-h"], ["--help"]) else 0
    name, harness = parsed
    try:
        r = hooks.run(name, sys.stdin.read(), harness=harness)
    except Exception as e:
        # Delivery fails open (a broken inbox hook must not stop the session); a guard fails closed — exit 2 blocks the
        # tool call in Claude Code and Codex alike, with the error as the reason.
        print(f"aimost hook {name}: {type(e).__name__}: {e}", file=sys.stderr)
        return 0 if name == "inbox" else 2
    if r.stdout:
        sys.stdout.write(r.stdout if r.stdout.endswith("\n") else r.stdout + "\n")
    if r.stderr:
        sys.stderr.write(r.stderr)
    return r.code
