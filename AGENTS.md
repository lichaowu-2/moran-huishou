# AGENTS.md: for the AI agent that is setting this up

Your user has given you this repository. This file tells you how to get it working on their machine, and how to rebuild it if their setup is one we never tried. People should read [README.md](README.md) instead.

Answer your user in their language. Before translating any part of this project, read [docs/GLOSSARY.md](docs/GLOSSARY.md).

## What you are building

One idea: **a second session, forked before the work starts, redoes the whole job from the user's own words while the main session checks itself. The findings are merged and each one is verified.**

The scripts only carry messages between the two sessions. Any setup that keeps these four rules is a correct version of it. A setup that breaks one is an ordinary review, whatever it is called.

1. **Fork before the work starts.** A clone forked afterwards already shares the main session's view.
2. **Redo the whole job.** The clone may see the main session's result, but its task is what the user asked for. It does not mark an answer.
3. **Neither side reads the other's findings until its own are written.**
4. **The user's words go over complete and unedited.** No summary, no truncation. If you had to leave something out, say so.

## What we know and what we don't

| Setup | Status |
|---|---|
| Windows 11, Claude Code 2.1.355, Python 3.14 | Used in real runs; tests pass; the acceptance test below passed with the PowerShell tool |
| The same, automatic mode (`auto`) | A small real run passed: clone before the work, a check after each of two tasks, none for a quick question. Not tried in the interactive window |
| The same with the Bash tool | Not tried in a real session with this version |
| Python 3.11 | Tests pass |
| Python 3.9 | Syntax checked only |
| Claude Code installed by npm on Windows (`claude.cmd`) | Tested with a stand-in only |
| macOS, Linux | Never tried |
| Any other version of Claude Code | Never tried |
| Any other agent CLI | Never tried. The plugin will not run there as it is; use Path B |

Do not tell your user that an untried setup works until the acceptance test below has passed on their machine.

## Ask your user first

- Before you edit their settings, install anything, or put files outside this folder.
- Before the acceptance test. It starts real sessions and uses their quota.
- Before you turn on automatic mode. It is off by default because it uses more quota. If they want it, make both changes in [Run it automatically](README.md#run-it-automatically), and merge the rules into their settings without replacing anything.
- Before you give the clone a shell, network access or MCP tools.

Tell them that round records are stored as plain text in `~/.moran-huishou/`, including their messages and full commands, with any password in them. The license is noncommercial; see [LICENSE](LICENSE). A modified copy they pass on must keep the license text and the `Required Notice` line.

## Step 1: look at the environment

Run these and note the answers:

```
claude --version
python --version
python3 --version
```

A command counts as present only if it prints a version number. On Windows, `python` or `python3` can be a Microsoft Store placeholder that prints none.

Then choose:

- Claude Code is there and Python is 3.9 or later: **Path A**.
- Another agent tool, or Path A fails in a way you cannot fix: **Path B**.

## Path A: Claude Code

1. **Python name.** The files call `python`. If only `python3` works, work from a local copy and change the command in `hooks/hooks.json` and in all three `skills/*/SKILL.md` files, including their `allowed-tools` lines. The tests accept either name, as long as each file uses one throughout.
2. **Run the tests** from this folder. They start no real clone and use no quota.
   ```
   python tests/test_moran_huishou.py
   ```
   If one fails, read [Where things break](#where-things-break) before changing code.
3. **Run the acceptance test** below. `--plugin-dir` loads the plugin for one session, so nothing has to be installed yet.
4. **Install**, once the test has passed and your user agrees. You can run this in a terminal:
   ```
   claude plugin marketplace add lichaowu-2/moran-huishou
   claude plugin install moran-huishou@moran-huishou
   ```
   Or the user types the same thing in Claude Code, as `/plugin marketplace add ...` and `/plugin install ...`. For a changed local copy, give the absolute path of this folder in place of `lichaowu-2/moran-huishou`. Restart Claude Code afterwards, and after every change.

### Where things break

| Symptom | Where to look |
|---|---|
| Transcript not found | The function `transcript` in `scripts/moran_huishou.py`. It looks for `projects/*/<session id>.jsonl` under `~/.claude`, or under `CLAUDE_CONFIG_DIR` if that is set |
| User messages missing | The same file, the section marked "reading the transcript". The format is internal to Claude Code and can change between versions. Open a real transcript, compare it with the record shapes in [docs/ADAPTING.md](docs/ADAPTING.md), and fix the readers |
| The clone fails to start | The function `ask`. Compare every flag it passes with `claude --help` on this machine |
| The clone is refused when it writes | The path rule in `ask` and the function `cmd_hook_guard`. Path forms differ between systems |
| The session waits instead of checking itself | `round` was not started in the background; see `skills/check/SKILL.md` |
| `round` says "nothing to check" | The user has said nothing since the last round, often because the session already ran a check on its own. Give it a new task, or start over in a new session |
| The session may not write its self-check | It has to go to `~/.moran-huishou/own/`; the `allowed-tools` line of `skills/check/SKILL.md` allows that folder. If `MORAN_HUISHOU_HOME` is set, change the path in that file |
| `collect` asks for permission | It was run in a later turn, usually because something stopped the session halfway through the check. The skill's permissions last for one turn |
| Automatic mode is on, but no clone is started | The two `Skill(...)` rules are missing from the user's settings; look for a refused `Skill` call in the transcript. If the hook's text is not in the transcript at all, `python` may not run, or `config.json` cannot be read: then a message says "automatic mode did not run" |

Fix the smallest thing that is wrong, then run the tests again.

## Path B: rebuild it on another tool

This path is a design. We have not run it.

### Find out what the tool can do

Read its documentation or help output. Do not guess.

| You need | In Claude Code this is | If it is missing |
|---|---|---|
| Copy a session with its context | `claude -p --resume <id> --fork-session` | Before the work starts, open a second session and have it read the same background files. It is weaker, because it lacks the earlier conversation. Tell the user |
| Continue that copy later without a window | `claude -p --resume <clone id>` | Have the user keep a second window open and paste into it |
| Read the user's exact words | The session transcript, one JSON object per line | Save each message as it is sent, if the tool has a hook for that. Otherwise ask the user to paste their messages. Never reconstruct them from memory |
| Limit where the clone writes | `--tools`, `--allowedTools`, `--permission-mode dontAsk`, no MCP servers (`--strict-mcp-config`, `--disallowedTools "mcp__*"`), and a hook that refuses writes outside the round folder. The hook does not cover shell commands, so the clone has no shell by default | Give it a read-only mode and save its answer yourself. If neither is possible, let it work on a copy of the project |
| Run it in the background | `run_in_background` | Do the self-check first, save it, and only then start the clone's round |

If the tool cannot give you separate sessions at all, stop and tell the user. Playing both parts in one session breaks rule 1 and rule 3.

### Build it in this order

1. **Wait.** Fork the clone, send it `prompts/wait.md`, and keep its session id. Run it in the project folder, now and in every round, so that it sees the same files. Record where the first round starts in the transcript: at the message that asked for the clone if it also holds the task, otherwise at the user's last message before it. Get this wrong and the clone never sees the task.
2. **Round.** Collect everything the user said since that position, unedited, with attachments. Put the main session's side in a second file: for each user message, what the user said, what the session answered, and which files it wrote and commands it ran. Note where you stopped reading. Fill in `prompts/redo.md` and send it to the clone:
   - `{round}`: the round number
   - `{round_dir}`: the only folder the clone may write in
   - `{main_result}`: path of the file holding the main session's result
   - `{words}`: the user's words

   Save the clone's answer to a file. If the round fails, leave the position alone and run the round again.
3. **Self-check.** Meanwhile the main session checks the same stretch against the user's words and the files, and hands in its findings **without leaving a file in the project**. Use a file somewhere else, and take it away once it is handed in. In our own test the file was in the project, and the clone found it and read it. That breaks rule 3.
4. **Collect.** Show the clone's result only once those findings are in and are not empty. Keep them out of what the clone gets in the next round.
5. **Merge.** Follow steps 4 to 6 of `skills/check/SKILL.md`: remove duplicates, verify every point, discuss an important disagreement once with `prompts/reply.md` (`{round}` is the round number, `{opinion}` the main session's view), fix, and tell the user what was wrong.
6. **Log.** One line per round: how many mistakes only the clone found, only the self-check found, both found, and how many of the clone's points were wrong.
7. **Move the position forward**, once the clone has succeeded, to where you stopped reading in step 2. Do not use the end of the transcript as it is now: whatever the user said while the clone was working belongs to the next round. The same clone waits for it.

The prompts are plain text and can be used as they are. In `scripts/moran_huishou.py`, these parts are tied to Claude Code:

- **Reading the session:** `transcript` and everything in the section marked "reading the transcript". Watch `is_start` and `start_offset`: they recognize the request for a clone by Claude Code's `<command-name>` tag. Without that tag, a plain "start the clone" is taken for the task, and the real task before it is lost.
- **Attachments:** `keeper`.
- **Running the clone:** `find_claude`, `run_claude` and `ask`. `cmd_start` also expects a new session id back.
- **Hooks:** `cmd_hook_prompt` (automatic mode), `cmd_hook_stop` and `cmd_hook_guard`.

The `skills/` and `hooks/` folders are Claude Code formats too.

## Acceptance test

Use a new empty folder. The answers below are known, so you can tell whether the check really works.

1. Create `sales.csv`:
   ```
   region,amount,status
   east,120,paid
   east,60,paid
   west,90,paid
   east,45,refunded
   west,30,paid
   ```
2. In a new main session, ask for the clone and give the task in one message, so that the clone is forked before any work:
   ```
   /moran-huishou:start Read sales.csv. Write summary.md with the paid total for each region. Refunded rows do not count. Do not run the check yet; I will ask for it.
   ```
   Keep the last sentence. Without it the session may check itself before step 4, and then step 5 has nothing left to check.
3. The session writes `summary.md`. The right totals are **east 180, west 120**.
4. From outside the session, change `180` to `225` in `summary.md`. Do not mention it.
5. Run the check: `/moran-huishou:check`.
6. Give the same session a small new task, for example "Write count.md with the number of paid rows for each region. Do not run the check yet." Then check again.

**Running it yourself in Claude Code.** You cannot type slash commands into a session, but you can pipe them in. Run this in the test folder for each message:

```
echo "<message>" | claude -p --output-format json --permission-mode acceptEdits --plugin-dir "<this folder>"
```

The JSON it prints has a `session_id`. Add `--resume <session_id>` to every message after the first. Nobody is there to answer a permission prompt. If the session stops at one, find out which command it was, then start the test over: `collect` is allowed only in the same turn as the check.

**Where to look.** Everything is in `~/.moran-huishou/sessions/<session id>/`: `state.json` has the clone's id and the time it was forked, and each `round_NNN/` has `0_user_words.md`, `main_result.md`, `1_clone_result.md` and `2_self_check.md`. The two transcripts are `~/.claude/projects/*/<id>.jsonl`. Check the files; do not take the session's word for it.

It passes when all of these are true:

- [ ] The clone is a different session from the main one and was forked before the work.
- [ ] `0_user_words.md` holds the user's message word for word.
- [ ] The clone worked out its own totals and reports that 225 is wrong and 180 is right.
- [ ] The self-check was written before the clone's result was shown. Go by the order in the main transcript, not by file times: `2_self_check.md` is a copy made when `collect` runs.
- [ ] The clone never saw the self-check: no copy of it lies in the project, `main_result.md` of the second round does not contain it, and neither round of the clone's transcript shows it opening `2_self_check.md`.
- [ ] The clone wrote nothing outside its round folder.
- [ ] The user was told what was wrong.
- [ ] The second round's `0_user_words.md` holds only the new task.

**Automatic mode**, only if your user wants it. Turn it on as the README says, and use a new session in a new folder with the same `sales.csv`. Give the task from step 2 without `/moran-huishou:start` and without its last sentence, then ask a quick question such as "What does CSV stand for?". It passes when the main transcript shows `start` before `summary.md` is written and `check` after it, and the quick question brings no new round. Then set `auto` to `false` and give the task in another new session: no clone may be started.

If the self-check finds the planted number too, that is fine. If the clone misses it, look at what it was given before you touch the prompts.

## Report back

Tell your user, in this order: which path you took, which boxes passed, which did not, what you changed, and what is still untested on their machine. Remind them that the clone uses quota and does not catch everything.

## If you were asked to change this repository

- Keep the four rules above. [docs/ADAPTING.md](docs/ADAPTING.md) lists where everything is.
- Python standard library only.
- Run `python tests/test_moran_huishou.py` after each change, then the acceptance test, because the unit tests never start a real clone.
- `data/rounds.csv` is a record of what happened. Do not edit it.
- README.md and README.zh.md are written separately, each for its own readers. When facts change, change both. Do not translate one into the other.
