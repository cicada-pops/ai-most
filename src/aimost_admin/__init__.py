"""Built-in optional plugin ``admin`` (admin spec): admin actions in the chat, asked for by a role's own bot and executed by
the edge after a confirmer's press — there is no admin secret on the owners' machines.

Off unless enabled: ``AIMOST_PLUGINS=admin`` where the edge runs and where ``aimost commands register`` runs (or
``PLUGINS=admin`` on that connection). The edge then needs ``EDGE_ADMIN_SECRET``, ``EDGE_ADMIN_CONFIRMERS``,
``EDGE_ADMIN_LOG_CHANNEL`` (and optionally ``EDGE_ADMIN_ORIGINS``, ``EDGE_ADMIN_STATE``, ``EDGE_ADMIN_HOLD_S``) — see
:mod:`aimost_admin.executor`.

    /agent admin <request post id>           a role's bot asks: a dry run, the request card in the log channel, a
                                             status line in the request's place
    /agent admin claim <request card id>     the token of a confirmed self-create, once, to the bot that asked
    /agent admin rollback <result post id>   a rollback, asked by the bot of the person who asked
    /admin …                                 the old command (``AIMOST_ADMIN_COMMAND``): it only names /agent admin
    aimost admin request --spec <file>|-     ask (as the session's role's bot) · aimost admin actions — the list
"""

from __future__ import annotations

NAME = "admin"
VERSION = "0.1.0"
KINDS = ("command",)


def register(reg) -> None:
    from aimost.commands import ROLES, Command
    from . import executor
    reg.command(Command("agent", "admin", "edge", "a role's bot asks for an admin action; a confirmer presses",
                        args="<request post id> | claim <request card id> | rollback <result post id>",
                        who=("peer",), handler=executor.agent_handler, min_args=1))
    # the old command stays registered for one release only to name the new way (design D5)
    reg.command(Command(executor.command_name(), "", "edge", "admin requests go through /agent admin now",
                        who=ROLES, handler=executor.handler))
    reg.edge_route(executor.BUTTON_PATH, executor.route)
    reg.startup(executor.startup_check)
    reg.edge_worker(executor.sweep_loop)        # the watch of one-time passwords (user-invite)
