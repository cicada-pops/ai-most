# Tasks — an admin-approved person, created by the edge

## 0. Probe the server before any code (answers design Q7, Q8 and Q9)

- [ ] Against the disposable Mattermost of `tests/integration/`: create a user with the edge's token and a generated password, and record whether it signs in (`RequireEmailVerification` on and off), the answer for an address and a login that are taken, and how `last_password_update` moves on a password change by the person and by `PUT /users/{id}/password`.
- [ ] Demote a new account to a guest, add it to a team and a public channel, and record what the guest sees; with `GuestAccountsSettings.Enable` off, record the answer.
- [ ] With a non-admin holding `system_user_manager` (when the stack's licence allows it), try `POST /users` and record the answer; record that `POST /users/{id}/demote` and `PUT /users/{id}/password` answer for the edge's token.
- [ ] Record the answers in `design.md` (Q7, Q8, Q9 closed) before group 1 starts.

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_admin_it.UserInvite.test_probe -v` — the check must catch: an admin-created account that cannot sign in, a password path that does not change what signs in, a taken address the server accepts, and a recorded answer the server does not give.

## 1. The executor action `user-invite` (red first)

- [ ] Write the failing tests first: `tests/test_admin.py` (UserInvite: only the edge forms it, the asker does not approve themselves, member end to end, guest needs a channel, channels are public and few, existing person refused the same way, a failed guest step leaves no reach, the origin `*` refused, calls stay on the paths).
- [ ] Add `user-invite` to `ACTIONS` and `ACTIONS_HELP`; `validate` takes `{"team", "login", "email", "role", "channels"}`, the login under `NAME` and not reserved, the address as one address, the role `member` or `guest`, the origin `*` refused.
- [ ] `plan`: the dry run reads `GET /config` (`PasswordSettings`, `GuestAccountsSettings.Enable`), the address and the login, the channels; refusals as in the spec; the card lines; the fingerprint over address, login, role and channels.
- [ ] The path list: the invitation's calls for `user-invite` only, `PUT /users/{id}/password` for an account the edge recorded.
- [ ] `execute`: create, demote (guest), team, channels, read back; a failure before the channels replaces the password and names the account; `done` or `partial N of M`.
- [ ] The press: the edge-authored post check, the asker's own press refused without spending the card, the owner exception.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_admin -v` — the check must catch: a request from a session or a client reaching a card, the asker approving their own card, a guest ever in the team as a member, a taken address or login reaching `POST /users`, a password set for an account the edge did not make, and an invitation call outside its paths.

## 2. The one-time password: delivery, claim, watch, burn (red first)

- [ ] Write the failing tests first: `tests/test_admin.py` (UserInvite: the password goes to the approver once, it is in no post, journal or log, the claim is for the approver only, an unchanged password is burned, a changed one is recorded).
- [ ] The generator from `PasswordSettings`; the answer to the press carries the value as an ephemeral text; the hold in the edge's state (0600), moved before read, removed after the window.
- [ ] `/user invite claim`: the approver only, once, within `EDGE_INVITE_HOLD_S`; refusals name the request, never the value.
- [ ] The temporary-password record and the sweep thread in `edge.py` (`EDGE_INVITE_SWEEP_S`, `EDGE_INVITE_TTL_H`): `changed`, `burned`, the log channel line.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_admin -v` — the check must catch: the password in any post, journal line, edge log or error text, a second claim that answers, a claim by the asker or another confirmer, a hold left after the window, a burn of an account the edge did not make, and a changed password that is burned.

## 3. Masking, limits and the journal (red first)

- [ ] Write the failing tests first: `tests/test_admin.py` (UserInvite: the address is masked in journal, log and errors, the limits are counted from the journal, status lists only the asker's own).
- [ ] The mask and the digest helper; every journal write, log line and carried error text of this action goes through it.
- [ ] The open-card and daily caps from the journal; the refusals journaled.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_admin -v` — the check must catch: a full address in the journal, the edge log, an error text or the asker's answer, a limit reset by a restart, a card posted for a refused request, and another person's request in `status`.

## 4. The command `/user invite` (red first)

- [ ] Write the failing tests first: `tests/test_commands.py` (UserInvite: the command forms the request, usage and refusals, a bot cannot ask), `tests/test_hooks.py` (PeerGuard: `aimost admin request` in a peer turn).
- [ ] Register `user invite`, `user invite status`, `user invite claim` in `commands.py`; the handlers in `edgecmds.py` — flags, the team of the channel, the answer; the help line.
- [ ] `aimost commands register` prints the `user` trigger.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_commands tests.test_hooks -v` — the check must catch: a flag taken from anywhere but the callback, a caller the origins do not name reaching a card, a malformed command recording an order, and a session's request in a peer turn that goes through.

## 5. Over the disposable Mattermost, and the spec gates

- [ ] `tests/test_admin_it.py` (UserInvite.test_creation_on_a_real_server with no bridge process, UserInvite.test_probe).
- [ ] The line in `docs/backlog.md` for the email and link ways; the glossary entry when the spec is applied.
- [ ] Spec gates green after the delta is applied.

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_admin_it -v` and `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_openspec_shape tests.test_prose_lines -v` — the check must catch: a created account that cannot sign in, a guest with a team-wide reach, an unchanged password that still signs in after the term, and a requirement without its `Test:` line.
