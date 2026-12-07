# Tasks — `aimost confirm --json` tells who pressed

## 1. Red tests first
- [ ] `tests/test_confirm.py` (Json): a confirmer's "yes" prints the object with `by` from the record; the owner's "no" prints the object and exits 1; without `--json` the id alone; an expiry prints nothing on stdout.
- Verify: the new cases fail on the current code.

## 2. The flag
- [ ] `confirm.request` returns the presser of a "yes" and carries it in the `ConfirmError` of a "no"; `cli_confirm` prints the object under `--json`.
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green.

## 3. Documents
- [x] `docs/authority.md`: the paragraph on how a session asks names `--json` and that who pressed comes from the record.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_prose_lines` — green.
