# Backlog — deferred ideas

One dated line per idea.
An idea becomes a change only through its own proposal; rejected ideas are not kept here (git and the openspec archives remember them).

- 2026-12-02 — `/bot enable`, `/bot remove`: the existing executor actions (`bot-enable`/`bot-delete`) behind the `/bot add` entry point once it ships — next change, `bot-lifecycle-commands`.
- 2026-12-02 — setup after creation as its own commands (`bot-setup-commands`): the reversible parameters of an existing bot, channels first, filling in from what first-bot owners actually ask for (the name prefix claim left this line 02.12 — it became the `bot-prefix-claim` change).
- 2026-12-02 — a personal-access-token surface to drive `/bot add` from a plugin (ordering from a CLI as the person themselves) — set aside while the chat command needs no credential at all; revisit only on a shown need.
- 2026-12-03 — per-adapter owner settings (`~/.config/aimost/adapters.toml`, sections keyed by the adapter `NAME`, read by the adapters themselves — never by the dispatcher): defaults live in the module, a documented example section is the rendered defaults kept honest by a test; the first tenant is `[claude] bin`, retiring the `AIMOST_CLAUDE_BIN` env bag — the file arrives with that first setting, not before.
- 2026-12-03 — wake migration: `aimost wake migrate` on an empty `wake rm` list, a `wake.list` symlink replaced by a regular file, and a host without systemd (macOS) that cannot migrate — each named by the migration instead of passing silently.
- 2026-12-03 — wake registry before the release: `TOML_REGISTRY_FIRST_RELEASE` is `0.1.25`; recheck it when the release is cut.
- 2026-12-03 — wake CLI small things: `wake show` output for an entry without an adapter, a BOM at the start of the registry file, and `wake add` resetting `relaunch` of an existing entry.
- 2026-12-03 — flaky test: `test_dispatch.Policy.test_a_read_launch_survives_a_rearm_as_read` sometimes errors in `tearDown` (the temporary directory is cleaned while a launch thread still writes); join the launch before cleanup.
