# Changelog

[中文](CHANGELOG.zh.md)

v4.2. The number follows the one we use in our studio. Versions 1 to 3 were programs that tried to spot a mistake while the session was working; they are retired and not included here. Version 4 is the clone. The first one published here is 4.2; the earlier numbers were only used by us.

**v4.2**

What changed is the order:

- 4.0: the clone did the work first, from your words only, and saw the session's result afterwards.
- 4.1: the clone read the session's result first, then did the whole work again from your words.
- 4.2: the same, and your session checks itself at the same time. The two lists are then merged, without working out how the clone got there.

In the program:

- `round` is one pass and runs in the background. The new `collect` takes the session's own check, waits for the clone, and then shows her result.
- The session writes its own check to `~/.moran-huishou/own/`, outside the project, so that the clone does not come across it. No permission is needed for that folder, and `collect` takes the file away.
- `log` now counts who found a mistake: only the clone, only your own check, or both. `--wrong` and `--missed` are gone. Lines logged by 4.0 are still read, and `stats` shows them on a line of their own.
- New setting `auto`, off by default. With it on, the session starts the clone and runs the check on its own, and you no longer type `start`. The clone then defaults to `sonnet` at `medium`, as we run it.
- `prompts/redo.md` replaces `pass1.md` and `pass2.md`.
- A round that 4.0 left half done is done again from its beginning.

**Changed before the first release (4.0.1)**

- A bare `/moran-huishou:start` now counts your last message before it as part of the first round.
- Starting again while some work is still unchecked says so.
- Works with the `claude.cmd` that npm installs on Windows (tested with a stand-in only), and refuses a `claude` found in the project folder.
- New `/moran-huishou:stats`.
- The skills only skip the confirmation for the script of this plugin, not for other commands that mention its name.
- An unknown key in `config.json` is reported, and a value of the wrong type gives a clear error.
- An unreadable line in the transcript is no longer skipped in silence, and a message half written when you run `start` is no longer lost.
- A slow reply can no longer set a finished round back.
- A transcript that got shorter, a damaged attachment, a ledger line cut off halfway and a damaged state file (also one with a missing or wrong value) are each handled or reported.
- Attachments sent on the same line as `start` are passed on, also when there is nothing else in it and no message before it. Commands keep their spaces and line breaks, except those at the very beginning and end; in `main_result.md` every line after the first is indented by two spaces.
- Rounds logged before a session's folder was made anew are no longer replaced in the total by new ones with the same number.
- A clone that cannot be ended after the time limit no longer keeps the command waiting.
