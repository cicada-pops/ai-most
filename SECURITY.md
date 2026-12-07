# Security policy

## Supported version

The latest release is supported; fixes land in the next one.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting for the repository.
Please do not open a public issue for something that lets one party act with another's authority.

## Threat model in short

Until the change `owner-word-forgery` is released, the 0.1.x line still trusts the properties of a post that a bot can write, so a session holding its bot's token can pass for the owner in the chat.
This change will close that: the owner's word will be accepted only when the chat server attests who gave it — a post by the owner's human account, a reaction by the owner's account, or a post by the edge account relaying a button press — and a bot's post, edit or file will never be evidence of the owner.

The rule targets an installation where the chat server is a separate host that the session's operating-system user cannot reach into; there it closes forging of the owner's "yes".
An installation where the chat server or the edge runs on the same machine under reach of the session's user (for instance the user is in the `docker` group and can read the edge container's environment) is a consciously accepted risk: the rule there protects only against injected text.
Run agents in a sandbox or inside a container; `aimost setup --check` warns when the edge container is reachable by the session's user.

The rule does not stop a command the guard's patterns do not recognise (for instance a direct call of the code host's merge API with `curl`), nor an edit of the owner's files the session can write (`peer-tools`, `peer-readonly`, `confirm-patterns`, `confirm-deny`, the marks `.chat` and `.peer`).
These are not protected while the session and the bridge share an operating-system user; the remedy is OS-level isolation.

A role session is trusted but steerable: the hooks, the confirmations and the sender weights guard against its mistakes and against text it was fed, not against a session that sets out to defeat its own machine.
It runs as the same operating-system user as the bridge, so it can read the bridge's configuration, skip a hook by changing its own settings and write its own inbox.
An owner who needs more runs the bridge and its state as a separate operating-system user; the project does not provide that today.

The full statement is documented in the change `owner-word-forgery` ([`openspec/changes/owner-word-forgery/`](openspec/changes/owner-word-forgery/)) and moves into the authority spec when the change is archived; the direction for isolation is in [`docs/backlog.md`](docs/backlog.md).
