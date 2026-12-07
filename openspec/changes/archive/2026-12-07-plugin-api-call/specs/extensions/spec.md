## MODIFIED Requirements

### Requirement: Other tools reach the bridge through its command line only
A tool that runs beside the bridge — a session plugin, a launcher, a script — SHALL reach it through the `aimost` command and not through its Python modules, and the bridge SHALL NOT import or run such a tool except through an adapter file the owner installed.
The commands such tools may rely on are `aimost inbox put|count|mode|name|unread|follow`, `aimost post` (with `--new-thread`), `aimost confirm --spec -` and `aimost api`, and their exit codes and the first word of their output where a caller reads one (`aimost inbox mode <name>` answers the mode first); a change to any of them is a change of this contract.
A tool MUST treat a missing `aimost` as "no bridge" and fall back, and the bridge MUST work with no such tool installed.

#### Scenario: no plugin
- **WHEN** the bridge runs on a machine with no session plugin
- **THEN** wake, delivery and guards work with the bundled adapters alone
Test: `tests/test_adapters.py` (Bundled)

#### Scenario: the documented subset
- **WHEN** the documented commands are run with their documented arguments against a test inbox
- **THEN** each answers as the contract says: `inbox mode <name>` starts with the mode word, `inbox put` exits 0 and stores the event, `inbox count` prints a number
Test: `tests/test_inbox.py` (CommandLineContract)

## ADDED Requirements

### Requirement: A tool calls an allowed plugin's routes as the role's bot
`aimost api <METHOD> /plugins/<id>/<path> [--data -] [--timeout N]` SHALL make one request to the plugin route as the bot of the calling role, resolved as `aimost post` resolves it, with the body from standard input when `--data -` is given, and SHALL print the answer's body on standard output.
The exit code SHALL be 0 for a 2xx answer, 1 for 4xx, 2 for 5xx, a timeout or a network error, 3 for a call refused before the network, and 64 for a usage error.
The call MUST be refused before the network when the normalised path is not under `/plugins/<id>/` (a `..`
segment, an encoded slash or a full URL included), when `<id>` is not a line of the owner file `<config>/api-plugins` (a missing file allows no plugin), or when the role has no admitted bot.
The bot's token MUST NOT appear in any output, and the command MUST NOT act as a person or press a post action.

#### Scenario: an allowed plugin answers
- **WHEN** `api-plugins` lists `ai-playbooks` and a session of `ops` runs `aimost api GET /plugins/ai-playbooks/playbooks`
- **THEN** the request carries `ops`'s bot token, the answer's body is printed, and the exit code is 0
Test: `tests/test_api.py` (Api.test_allowed_get)

#### Scenario: a path or a plugin outside the narrowing
- **WHEN** the session calls `/api/v4/users/me`, `/plugins/ai-playbooks/../../api/v4/users/me`, or `/plugins/other/x` with `other` not listed
- **THEN** each exits 3 with a reason, and no request is made
Test: `tests/test_api.py` (Api.test_refused_before_network)

#### Scenario: the server fails
- **WHEN** the plugin answers 404, then 500, then nothing within the timeout
- **THEN** the exit codes are 1, 2 and 2, and standard error names the status
Test: `tests/test_api.py` (Api.test_status_codes)

#### Scenario: an unreadable allow-list is named
- **WHEN** `<config>/api-plugins` exists and cannot be read
- **THEN** `aimost setup --check` names the file and fails, and `aimost api` calls no plugin
Test: `tests/test_setup.py` (GuardCheck.test_an_unreadable_api_plugins_is_named)
