# Tasks — plugin-api-call

## 1. The command, red first

- [ ] Tests first (`tests/test_api.py`), against a fake server: a GET of an allowed plugin prints the body and exits 0; a 404 exits 1, a 500 and a timeout exit 2; a path outside `/plugins/<id>/`, a `..`
  segment, an encoded slash, a full URL and a plugin not in `api-plugins` exit 3 with no request made; a missing `api-plugins` allows nothing; `--data -` sends standard input as JSON; the token appears in no output.
- [ ] `src/aimost/cli_api.py` and the subcommand in `cli.py`; the role and connection resolved as in `cli_post`.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_api -v` — the check must catch: a request made for a refused path, a status mapped to the wrong code, a token in output.

## 2. The contract and the gates

- [ ] `extensions`: the command in the list of commands other tools may rely on; `aimost setup --check` names an unreadable `api-plugins`.
- [ ] Full suite and the spec gates green; the change applied and archived.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests`.
