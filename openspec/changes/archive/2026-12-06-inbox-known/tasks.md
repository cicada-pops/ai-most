# Tasks — inbox-known

## 1. The answer, red first

- [ ] Tests first (`tests/test_inbox.py` Known): the four scenarios of the requirement — a ready role, a `warn` role, an unknown role, nothing written or launched — plus several roles in one call keep their order and the exit code is 1 when any one fails, and an adapter whose `find` raises or times out gives `has_resume_session` none and `wakes_closed` false.
- [ ] One reading function beside the dispatcher's registry and adapter code (registry entry with the default relaunch applied, the adapter, a bounded `find`), and the `known` subcommand in `src/aimost/cli_inbox.py` with `--json` and the text form.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k Known -v` — the check must catch: a `warn` role reported as woken, a role that is in the registry but has no session reported as woken, an exit code 0 when one role of several fails, and any file written or process started by the command.

## 2. Docs and the gates

- [ ] `docs/adapters.md`: one paragraph on `aimost inbox known` next to the wake registry, for tools that hand work to roles.
- [ ] Full suite and the spec gates green.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` and `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_openspec_shape -k test_glossary -k test_prose_lines -k DiagramTitles` — the check must catch: a requirement without its `Test:` line and a broken glossary link.
