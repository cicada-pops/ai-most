# A narrow call of a plugin's routes as the role's bot: `plugin-api-call`

## Why

A tool beside the bridge — a playbook tool, a planning plugin's client — needs to call the routes of its own server-side plugin (`/plugins/<id>/…`) as the calling role's bot.
The bot's token is the bridge's: a tool must not read the bridge's files, and the bridge must not become a general chat client for an agent.
The bridge itself needs the same call to ask a plugin whether it recorded an answer it marked `done` (`owner-word-forgery`, D7).

## What changes

- A new command `aimost api <METHOD> /plugins/<id>/<path> [--data -]`: one request as the bot of the calling role, found the way `aimost post` finds it; the body from standard input, the answer's body on standard output, the HTTP status mapped to the exit code.
- Only a path under `/plugins/<id>/` of a plugin the owner allowed in `<config>/api-plugins` is called; any other path, and any plugin not listed, is refused before the network.
- The command joins the commands other tools may rely on.

## Out of scope

- Pressing a post action or acting as a person: the call is made only as the role's bot.

## Impact

- Affected spec: `extensions` (the command line contract; a new requirement for the call).
- Affected code: `src/aimost/cli_api.py` (NEW), `src/aimost/cli.py` (the subcommand), `src/aimost/mattermost.py` (a raw request if none fits).
- Tests: `tests/test_api.py` (NEW).
