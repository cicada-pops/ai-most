## ADDED Requirements

### Requirement: A confirmation tells who pressed
`aimost confirm --json` SHALL print on stdout one JSON object naming the press that ended the wait: on a "yes" (exit code 0) the fields `id`, `answer` (`yes`), `by` (the presser's login), `user_id` and `record` (the id of the *[edge account](../../../../../docs/glossary.md#edge-account)*'s record), on a "no" (exit code 1) the fields `id`, `answer` (`no`), `by` and `user_id`.
`by` and `user_id` SHALL come from the *edge account*'s record of the press and MUST NOT come from the *[card](../../../../../docs/glossary.md#card)*'s text, its properties or the caller's arguments.
Without `--json` the output SHALL stay as it was: the id on a "yes", nothing on stdout on a "no".
On an expiry or a refusal (exit codes 2, 3 and 4) `--json` SHALL print nothing on stdout.
`--to` SHALL stay a mention: a "yes" of any allowed presser — the *[owner](../../../../../docs/glossary.md#owner)*, a co-*owner* or a *[confirmer](../../../../../docs/glossary.md#confirmer)* — returns exit code 0 whatever `--to` named, and a caller that needs a particular person compares `by`.

#### Scenario: a confirmer presses "yes"
- **WHEN** a role runs `aimost confirm --json --to xoma --spec step.json`, and `xoma`, a *confirmer* of the role, presses "✅ Confirm"
- **THEN** exit code 0 and stdout is `{"id": "<id>", "answer": "yes", "by": "xoma", "user_id": "<his id>", "record": "<record id>"}`
Test: `tests/test_confirm.py` (Json.test_yes_names_the_presser)

#### Scenario: the owner presses "no"
- **WHEN** the same confirmation is cancelled by the *owner* with "❌ Cancel"
- **THEN** exit code 1 and stdout is `{"id": "<id>", "answer": "no", "by": "<owner>", "user_id": "<owner's id>"}`
Test: `tests/test_confirm.py` (Json.test_no_names_the_presser)

#### Scenario: without the flag
- **WHEN** a role runs `aimost confirm --spec step.json` and the *owner* presses "✅ Confirm"
- **THEN** stdout is the id alone, as before
Test: `tests/test_confirm.py` (Json.test_without_the_flag_the_id_alone)
