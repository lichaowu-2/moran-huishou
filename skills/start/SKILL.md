---
name: start
description: Fork a clone from this session before a piece of work begins, so it can later redo the work from the same starting line while you check your own, and catch mistakes. Use when the user asks for a clone, or at the start of long or costly work if they have asked for one every time.
allowed-tools: Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" *) PowerShell(python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" *)
---

Fork the clone now, before any of the work is done. If the session still needs background to understand the task (project notes, a handoff), read that first, because the clone knows only what you know at this moment.

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" start --session "${CLAUDE_SESSION_ID}"
```

The first check covers the user's last message before this one, so a task they have already given counts. If the command prints a note about messages that were never checked, pass it on.

Tell the user in one line that the clone is waiting, then carry on with the work. Do not mention it again until there is something to compare.

When a stretch of work is finished, use the `check` skill. Good moments: something is about to be handed over or become expensive to change, or the session is about to be cleared.
