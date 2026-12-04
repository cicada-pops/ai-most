# Tasks — `cli-peer-wake`

## 1. The wake
- [x] `dispatch._peer_lines`: unread, visible, kind `message`, no `via`, not held.
- [x] `_one` in `cli`: no peer events — unchanged (`mode-cli`); peer events — `_cli_peer_wake`: live idle (or busy with an ended turn) is woken with N = peer events, `waiting` and `busy` are skipped, no live session logs once an hour and skips `cli-no-live`.
- [x] The busy resolution shared in `_resolve_busy`.
- Verify: `tests/test_dispatch.py` (`CliPeerWake`, `CliMode`, `Trace`).

## 2. Words
- [x] `trace_story.SKIP_WORDS` and `docs/trace.md` name `cli-no-live`.
- [x] The spec delta and the `dispatch.py` header say the narrowed rule.
- Verify: `python3 -m unittest discover -s tests -t tests` (glossary and openspec gates included).
