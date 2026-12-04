# Tasks — an admin-approved person, created by the edge

## 0. Probe the first sign-in before any code (the answers go into design D4 and D12)

- [x] Against the disposable Mattermost of `tests/integration/` (SMTP off, `EnableUserCreation` off, `RequireEmailVerification` off, no licence, like the chat host): create a user with the edge's token and a generated password, add it to the team, and record whether it signs in with that password.
- [x] Record the answer for an address and a login that are taken, how a password change by the person and by `PUT /users/{id}/password` shows to an admin (`last_password_update` is hidden from every admin token; the person's audit record is the signal, design D4), and what the replaced password does to the person's sessions.
- [x] Record the answers in `design.md` before group 1 starts.

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_admin_it.UserInvite.test_probe -v` — the check must catch: an admin-created account that cannot sign in, a password path that does not change what signs in, a taken address the server accepts, and a recorded answer the server does not give.

## 1. The executor action `user-invite` (red first)

- [x] Write the failing tests first: `tests/test_admin.py` (UserInvite: only the edge forms it, the asker does not approve themselves, member end to end, guest is refused clearly, channels are public and few, existing person refused the same way, a failed team step leaves no reach, the origin `*` refused, calls stay on the paths).
- [x] Add `user-invite` to `ACTIONS` and `ACTIONS_HELP`; `validate` takes `{"team", "login", "email", "role", "channels"}`, the login under `NAME` and not reserved, the address as one address, the role `member` and `guest` refused with its message, the origin `*` refused.
- [x] `plan`: the dry run reads `GET /config` (`PasswordSettings`), the address and the login, the channels; refusals as in the spec; the card lines; the fingerprint over address, login, role and channels.
- [x] The path list: the invitation's calls for `user-invite` only, `PUT /users/{id}/password` for an account the edge recorded.
- [x] `execute`: create, team, channels, read back; a failure before the channels replaces the password and names the account; `done` or `partial N of M`.
- [x] The press: the edge-authored post check, the asker's own press refused without spending the card, the owner exception.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_admin -v` — the check must catch: a request from a session or a client reaching a card, the asker approving their own card, a guest accepted as a role, a taken address or login reaching `POST /users`, a password set for an account the edge did not make, and an invitation call outside its paths.

## 2. The one-time password: delivery, claim, watch, burn (red first)

- [x] Write the failing tests first: `tests/test_admin.py` (UserInvite: the password goes to the approver once, it is in no post, journal or log, the claim is for the approver only, an unchanged password is burned, a changed one is recorded).
- [x] The generator from `PasswordSettings`; the answer to the press carries the value as an ephemeral text; the hold in the edge's state (0600), moved before read, removed after the window.
- [x] `/user invite claim`: the approver only, once, within `EDGE_INVITE_HOLD_S`; refusals name the request, never the value.
- [x] The temporary-password record and the sweep worker (`sweep_loop` in `executor.py`, registered by `aimost_admin/__init__.py` as the plugin's edge worker; `EDGE_INVITE_SWEEP_S`, `EDGE_INVITE_TTL_H`): the person's own `completed` password line in `GET /users/{id}/audits` after the account's creation is `changed`, none within the term is `burned`, the log channel line; the path `GET /users/{id}/audits` joins the list for `user-invite`.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_admin -v` — the check must catch: the password in any post, journal line, edge log or error text, a second claim that answers, a claim by the asker or another confirmer, a hold left after the window, a burn of an account the edge did not make, and a changed password that is burned.

## 3. Masking, limits and the journal (red first)

- [x] Write the failing tests first: `tests/test_admin.py` (UserInvite: the address is masked in journal, log and errors, the limits are counted from the journal, status lists only the asker's own).
- [x] The mask and the digest helper; every journal write, log line and carried error text of this action goes through it.
- [x] The open-card and daily caps from the journal; the refusals journaled.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_admin -v` — the check must catch: a full address in the journal, the edge log, an error text or the asker's answer, a limit reset by a restart, a card posted for a refused request, and another person's request in `status`.

## 4. The command `/user invite` (red first)

- [x] Write the failing tests first: `tests/test_commands.py` (UserInvite: the command forms the request, usage and refusals, a bot cannot ask), `tests/test_hooks.py` (PeerGuard: `aimost admin request` in a peer turn).
- [x] Register `user invite` (with `status` and `claim` as its subcommands) and write its handler in `edgecmds.py`, which holds the registry the core reads — flags, the team of the channel, the answer; the help line; `commands.py` is not changed.
- [x] `aimost commands register` prints the `user` trigger.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_commands tests.test_hooks -v` — the check must catch: a flag taken from anywhere but the callback, a caller the origins do not name reaching a card, a malformed command recording an order, and a session's request in a peer turn that goes through.

## 5. Over the disposable Mattermost, and the spec gates

- [x] `tests/test_admin_it.py` (UserInvite.test_creation_on_a_real_server with no bridge process, UserInvite.test_probe).
- [x] The lines in `docs/backlog.md` for the email way and the guest role; the glossary entry when the spec is applied.
- [x] Spec gates green after the delta is applied.

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_admin_it -v` and `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_openspec_shape tests.test_prose_lines -v` — the check must catch: a created account that cannot sign in, an unchanged password that still signs in after the term, and a requirement without its `Test:` line.
