---
name: stats
description: Add up the rounds logged so far.
disable-model-invocation: true
allowed-tools: Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" *) PowerShell(python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" *)
---

Run this and show the user what it prints.

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" stats
```
