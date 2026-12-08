# Design: a press record in the card

## Decisions

### D1. The card carries the record because no bot can change it
The *[bridge](../../../docs/glossary.md#bridge)* trusts a record post because the server names its author, the *[edge account](../../../docs/glossary.md#edge-account)*, and a *[bot](../../../docs/glossary.md#bot)* cannot write as it.
A *[card](../../../docs/glossary.md#card)* is a post of the same account, and since `edge-cards` no role's *bot* holds the right to change another account's post (`aimost setup --check` fails otherwise), so its properties are the *edge*'s as much as a record post is.
A pin press is on a *bot*'s post, which the *bot* may change, so it keeps its post.

### D2. One write
The entry is added in the patch that already writes the displayed choice (`aimost_answers`, `aimost_confirm`), so the *card* never shows a choice without its record or the reverse.
The *[edge](../../../docs/glossary.md#edge)* reads the props fresh, appends, patches, and keeps the returned `edit_at`; the *edge* serves one request at a time, so two presses at once are two writes in a row and both entries stay.

### D3. Ids and time
A record post's id and `create_at` come from the server; an entry has neither, so its id is `<card post id>:<n>` and its time is the *edge*'s `at`.
The *edge* is trusted for the time already — it writes `at` into every record — so the 15-minute window of a confirmation reads `at` for an entry.

### D4. Off by setting, on by default
`EDGE_PRESS_POSTS=off` is the *edge*'s, because the *edge* writes the records; the *bridge* reads both shapes always, so it needs no setting.
The default stays `on`: a *bridge* of an older release reads only record posts.

## Risks
- A system admin can still edit a *card* and its list, as they can edit a record post today; neither is in the threat model of a role session.
- The props of a *card* grow with each press; a question has a few parts and a confirmation one press, so the list stays small.
