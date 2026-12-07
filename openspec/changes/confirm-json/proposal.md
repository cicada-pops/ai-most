# `aimost confirm --json` tells who pressed

## Why

A plan step may belong to a person other than the *[owner](../../../docs/glossary.md#owner)*: a *[confirmer](../../../docs/glossary.md#confirmer)* of the role presses its confirmation.
`aimost confirm` prints only the confirmation's id on a "yes" and nothing on a "no", so a caller cannot tell who pressed: the *owner*, or the person whose step it is.
A tool that records the step's outcome then writes the name from its own configuration, which is a forged attribution.
The *[bridge](../../../docs/glossary.md#bridge)* already knows who pressed: the press record of the *[edge account](../../../docs/glossary.md#edge-account)* names the presser.

## What changes

- `aimost confirm --json` prints one JSON object on stdout: on a "yes" (exit 0) `{"id", "answer": "yes", "by", "user_id", "record"}`, on a "no" (exit 1) `{"id", "answer": "no", "by", "user_id"}`.
  `by` and `user_id` come from the *edge account*'s record of the press, never from the post or from the caller.
- Without `--json` the output is as today: the id on a "yes", nothing on a "no", so existing callers do not break.
- On an expiry or a refusal (exit codes 2–4) `--json` prints nothing on stdout; the reason stays on stderr.
- `--to` keeps meaning a mention only: a "yes" of any allowed presser returns 0, and a caller that needs a particular person compares `by` itself.

## Impact

- Affected specs: `authority` (one requirement added).
- Affected code: `src/aimost/cli_confirm.py`, `src/aimost/confirm.py` (`request` returns the presser; the ❌ path carries the record), `tests/test_confirm.py`.
- Callers: a plan tool that runs steps of several people reads `by`; no other caller changes.
