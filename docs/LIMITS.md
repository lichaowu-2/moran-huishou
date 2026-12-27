# Limits and details

[中文](LIMITS.zh.md) · [Back to the README](../README.md)

The README has the ones that matter most. This is the full list.

- It reads the session transcript, whose format is internal to Claude Code and may change. That code is in one marked section of `scripts/moran_huishou.py`. Tested on Claude Code 2.1.355 on Windows; not yet on macOS or Linux.
- The clone sees your files as they are now, after the session changed them. It is also given the session's result before it starts. The prompt tells it to do its own work and not to copy, but nothing prevents it.
- The session and the clone are each told not to look at the other's notes before their own are written. The program shows the clone's result only when your session hands in its own check, but it does not lock the file, and it cannot tell whether that check was done with care. The `check` skill has the session write its own check in `~/.moran-huishou/own/`, because in a test the clone came across one left in the project and read it. Nothing stops the clone from opening it there.
- The session can only check itself in the meantime if it runs the round in the background, as the `check` skill tells it to. If it does not, it does its own check afterwards.
- It passes on what you typed, your answers to the session's questions, and attached images and documents. An attachment it cannot save is marked as missing. Text you add after `/moran-huishou:check` is not passed on.
- If a line of the transcript cannot be read (it is not a complete JSON object), it may hold something you said, so `start` or `check` stops and names the line instead of going on without it. To continue, say what to do next and start a new clone; the stretch before that is not checked. A last line that is still being written is not an error: the next round reads it. A line that can be read but is laid out in a way the program does not know is not noticed, and what it held is left out.
- If the transcript was shortened or replaced, `check` stops and asks for a new `start`, which begins at your last message. It can tell only when the place it had reached is no longer the end of a line; a replacement that happens to have a line end exactly there is not noticed.
- One session runs one `start`, `check` or reply at a time. (Its own check, `log` and `status` do not have to wait for the clone.) A second one waits about ten seconds, then stops and says so. `collect` waits up to nine minutes, since the clone may still be at work. The exception is a session's very first `start`: until it has finished, `check` says at once that no clone is waiting.
- If the clone goes over the time limit, its process is ended. If that fails, the command still stops after a few seconds and says the clone may still be running. Wait until it has ended before you try again, or its late result may overwrite the new one.
- If you fix something after a check without saying anything more to the session, the next round does not look at that fix.
- Automatic mode (`auto`) works by a hook that hands the session a short note with each of your messages: start a clone first, check when done. The session decides whether to follow it and what counts as a piece of work; nothing forces it. The note uses a little quota too. If the hook fails, your message still goes through and you are told "automatic mode did not run". We have only run it in small tests through `claude -p`, not in the interactive window.
- Your own Claude Code hooks and settings also apply inside the clone, for example a hook that plays a sound or sends a message.
- If you start late, the clone shares whatever wrong idea the session already had.
- If a stretch begins with a background notification waking the session, before you have said anything, what the session says until your next message is not passed to the clone.

## Installation details

- If your system only has `python3`, change the command in `hooks/hooks.json` and the three `SKILL.md` files.
- If npm installed Claude Code on Windows, the command is `claude.cmd`. We only tested that with a stand-in `claude.cmd`, not with a real npm installation, and it cannot take folder names or settings that contain any of `& | < > ^ % !`.
- You can give the task before `/moran-huishou:start`, after it, or on the same line. The first check begins at your last message before a bare `start`.

## Where things are kept

- Rounds are in `~/.moran-huishou/sessions/`. They hold your messages, the session's answers, file paths and the full text of every command it ran, all in plain text. **A password or key inside a command is stored too.** That is why they stay out of your repository.
- The notes you log go to `~/.moran-huishou/ledger.jsonl`. Delete either whenever you like.
- The session writes its own check to `~/.moran-huishou/own/`, and `collect` moves it into the round's folder. If you set `MORAN_HUISHOU_HOME`, change that path in `skills/check/SKILL.md` too.
- Clones are ordinary Claude Code sessions, so their transcripts stay with your other sessions.
- `/moran-huishou:stats` adds up the rounds you have logged. If a round was logged twice, the later one counts. If you remove or rename a session's folder and start again, the new rounds are added to the old ones. A line in the ledger that cannot be read is left out, and the total says which one.
