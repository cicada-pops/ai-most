---
description: Show or set this session's inbox mode — cli, chat or auto (answered by the bridge's hook, no model turn)
---

The bridge's prompt hook answers `/session-mode [cli|chat|auto]` itself and refuses the prompt, so it never reaches you.

If this prompt did reach you, the hook did not run: say only that the ai-most bridge is not set up here, and do nothing —
write no mode file and run no command.
