# Tasks — a person asks the edge to delete posts: `/post delete`

## 1. Red tests first
- [x] `tests/test_commands.py` (PostDelete): the request is formed with the callback's origin and the posts' ids; links and bare ids, a duplicate counted once; the usage line for no reason, no post, 101 posts, another server's link; "not found or not visible" for a missing post and for a channel the asker is not in, with the same words; a bot and a caller the list does not name are refused; no plugin — "not set up".
- Verify: the new cases fail on the current code.

## 2. The command
- [x] `commands.py`: the registry entry `post` (kind `edge`, open to `owner` and `person`), its help.
- [x] `edgecmds.py`: `post_delete` — parse, the membership check through the edge account (`GET /posts/{id}`, `GET /channels/{id}/members/{user id}`), then `admin.command_request` with `posts-delete`, as `user_invite` does.
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green.

## 3. Over a real server
- [x] `tests/test_admin_it.py` (PostDelete): on the disposable Mattermost a person named in `EDGE_ADMIN_ORIGINS` asks for two posts of a channel they are in, a confirmer presses, both posts are gone; a post of a channel they are not in is refused.
- Verify: `AIMOST_IT=1 python3 -m unittest tests.test_admin_it` — green.

## 4. Documents
- [x] `docs/admin-relay.md`: the ways to ask — `/post delete` next to `/user invite` and `/bot add`, and the `posts-delete=<login>` line of `EDGE_ADMIN_ORIGINS`.
- [x] `README.md`: `/post delete` in the list of commands.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_glossary` — green.
