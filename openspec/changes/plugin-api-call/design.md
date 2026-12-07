# Design: `plugin-api-call`

## Decisions

### D1. The path is the narrowing

The command takes a method and a path, and the path MUST start with `/plugins/<id>/` after normalisation: a `..`
segment, an encoded slash, a query that names another path, or a full URL are refused.
The id MUST be a line of `<config>/api-plugins` (one plugin id per line, blank lines and `#` comments ignored), an owner file like `peer-tools`; a missing file allows nothing.
Plugin routes are served at `<server>/plugins/<id>/…`, outside `/api/v4`; the bridge prefixes only the server's address.

### D2. Who calls

The request carries the token of the calling role's bot: the role from `AIMOST_ROLE` or the session's name, the connection from `--via` or the role's own, as `aimost post` resolves them.
No role, no bot, or a role not admitted is refused before the network.
The token is never printed and never put into the environment of anything the command starts.

### D3. Methods, body and answer

Methods: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`.
`--data -` reads the body from standard input and sends it as `application/json` when it parses as JSON, otherwise as text; without `--data` no body is sent.
Standard output carries the answer's body as received; standard error one line with the status when it is not 2xx.

Exit codes: 0 — 2xx; 1 — 4xx; 2 — 5xx, no answer within the timeout (10 seconds, `--timeout N`) or a network error; 3 — refused before the network (path, plugin not allowed, no role or bot); 64 — usage.

### D4. The bridge's own use

The check of a `done` answer (`owner-word-forgery`, D7) calls the same function with the role bot of the question; a plugin id taken from a `done` mark is also checked against `<config>/api-plugins`, so a mark cannot send the bridge to a plugin the owner did not allow.

### D5. What the narrowing does not do

A session that shares the bridge's operating-system user can read the bot's token anyway; the narrowing keeps `aimost api` from being the agent's general chat client, not from a session set on getting around it (`authority`, threat model).
What the bot may do on a route is the plugin's and the server's decision.
