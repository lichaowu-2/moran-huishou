# Adapting it

The idea is small: fork a clone before the work, let her redo it from the user's own words while the session checks itself, then merge what both found. The program only carries messages between the two sessions. Most of what you will want to change is in the prompts.

## Keep these four

Without them it turns into an ordinary review:

1. **Fork before the work starts.** A clone forked afterwards already shares the session's view.
2. **She does the whole work again.** She sees the session's result, but her task is what the user said. If she only looks for faults in the answer, she looks where the answer points.
3. **Neither side reads the other's notes before its own are written.** Otherwise the two lists lean on each other. `collect` gives out her result only against the session's own check.
4. **She gets the user's words unedited, and all of them.** A summary written by the session carries the session's misreading with it. The same goes for cutting: if you shorten the material to save tokens, what you cut may be the part that mattered.

## Where things are

| To change | Look at |
|---|---|
| What she is told while waiting, her limits | `prompts/wait.md` |
| How she redoes the work, what she reports | `prompts/redo.md` |
| Which kinds of mistake she looks hardest at | `prompts/redo.md`, the two bullets under "Look hardest" |
| How the session checks itself, how the two lists are merged | `skills/check/SKILL.md` |
| How a disagreement is settled | `prompts/reply.md`, `skills/check/SKILL.md` |
| What the session is told in automatic mode, and when to check | `prompts/auto_start.md`, `prompts/auto_check.md` |
| Automatic mode, model, tools, time limit | `~/.moran-huishou/config.json` |
| How the transcript is read | `scripts/moran_huishou.py`, section "reading the transcript" |
| How the clone is started, what she may write | same file, `ask` and `cmd_hook_guard` |

Placeholders the program fills in: `redo` has `{round}`, `{round_dir}`, `{main_result}`, `{words}`; `reply` has `{round}`, `{opinion}`.

## One round, step by step

1. `start` notes the message that asked for the clone (it may also hold the task; if it holds nothing else, the user's last message before it) and forks the session. The clone answers "Waiting".
2. `round` reads the transcript from that point and pulls out the user's words, the session's answers, and the files it wrote and commands it ran. They go into `0_user_words.md` and `main_result.md`. The session runs this in the background.
3. The clone gets both, reads them, and does the work again in one pass. Her result is `1_clone_result.md`. If this fails, running `round` again does the round over.
4. Meanwhile the session checks the same stretch and writes down what it finds in `~/.moran-huishou/own/`, outside the project so that the clone does not come across it. The skill may write there without asking. `collect` takes the file away and stores it as `2_self_check.md`, waits for her, and prints her result. It stops if the check is missing or empty.
5. The session merges the two and checks each point once. If something that matters is still in dispute, one exchange is allowed: `3_main_view.md`, `4_clone_reply.md`.
6. `log` adds a line to `ledger.jsonl`, with who found what. The next round starts where this one stopped reading, so anything the user said while the clone was working is in it.

## Changes you may want

- **Your own two kinds of mistake.** Ours came from our own records. Log some rounds, see what your sessions get wrong most, and put that in `redo.md`. When we tried a different pair, false alarms went up, so test a change before you trust it.
- **Another agent tool.** You need three things from it: forking a session, resuming it without a window, and a transcript you can read. Rewrite `transcript`, the whole section "reading the transcript", `keeper`, `find_claude`, `run_claude`, `ask` and the three hook commands, and replace `skills/` and `hooks/`. Take care with `is_start` and `start_offset`: they look for Claude Code's `<command-name>` tag, and without it the first round can miss the task. [AGENTS.md](../AGENTS.md) goes through it step by step.
- **Letting her run tests.** See `tools` and `allow` in the README. The write guard does not cover shell commands.

What the tests cover: `Transcript` is how the session record is read, `Flow` is the order of one round, `Together` is that the session is free while she works, `Guard` is where the clone may write, `Automatic` is the hook of automatic mode. To try a local copy, run `/plugin marketplace add <folder>`, install from it, and restart Claude Code after each change.

The records it reads are one JSON object per line. The shapes that matter:

```
{"type":"user","origin":{"kind":"human"},"message":{"content":"fix it"}}
{"type":"user","toolUseResult":{"answers":{"Which one?":"The second"}},"message":{"content":[{"type":"tool_result"}]}}
{"type":"attachment","attachment":{"type":"queued_command","prompt":"typed while it worked","origin":{"kind":"human"}}}
{"type":"assistant","message":{"content":[{"type":"text","text":"Done."},{"type":"tool_use","name":"Edit","input":{"file_path":"a.md"}}]}}
```

After a change, run `python tests/test_moran_huishou.py`. The tests do not start a real clone, so also try one round on a small project with a mistake you planted.
