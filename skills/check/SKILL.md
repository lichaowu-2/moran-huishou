---
name: check
description: Have the clone redo the finished work from the user's own words while you check the same work yourself, then merge what both found. Use when a stretch of work is done and a clone was started earlier, before handing work over or clearing the session, or when the user asks for a check.
allowed-tools: Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" *) PowerShell(python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" *) Edit(~/.moran-huishou/own/**)
---

1. Start the round **in the background** (`run_in_background`), so that your hands are free. It takes a few minutes. The clone gets the user's words and your result, and does the work again.

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" round --session "${CLAUDE_SESSION_ID}"
   ```

2. Without waiting for her, check the same stretch yourself. Go back to the user's words, reopen the files, run the numbers again; do not settle it from memory. Write what you find, with what each point rests on, to `~/.moran-huishou/own/${CLAUDE_SESSION_ID}.md`, using the Write tool and the full path of the home folder. If you find nothing, write that. Never put it in the project: she looks through the project and would read it. The next command takes the file away. Do not mention it to the user, because she gets your answers in the next round. Do not fix anything yet: she is reading the same files. Until your file is finished, do not look in the round folder or at anything of hers.

3. As soon as your check is written, hand it in and get hers. Do this in the same turn, with a timeout of ten minutes: the command waits until she has finished.

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" collect --session "${CLAUDE_SESSION_ID}"
   ```

   It stops if your check is missing or empty, and says where it looked. If she is still working after nine minutes it says so; run it again. If it says that no round has finished, the background command failed: read its output, then start the round again. Your check still counts. The later notice that the background command has ended needs nothing from you.

4. Read her result and merge the two lists: the same point found twice becomes one. Go and check every point once, hers and yours alike. She is a second attempt, not a judge, and she is wrong some of the time. Do not accept a point because it sounds careful, and do not reject one because you remember it differently. Do not spend time on guessing how she got there.

5. Only if you disagree on something that matters, write your view to `~/.moran-huishou/own/${CLAUDE_SESSION_ID}-view.md` and discuss it once:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" reply --session "${CLAUDE_SESSION_ID}"
   ```

6. Fix what was wrong. If something you already told the user was wrong, tell them plainly what it was and what is true.

7. Log the round. Count each mistake or omission you confirmed once, by who found it: only the clone, only your own check, or both. `--clone-wrong` is the number of her points that turned out not to be true.

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/moran_huishou.py" log --session "${CLAUDE_SESSION_ID}" --clone-only <n> --self-only <n> --both <n> --clone-wrong <n> --note "<one line>"
   ```

If it says no clone is waiting, the work began without one. Say so. A clone forked now shares your current view, so start one for the next stretch instead.
