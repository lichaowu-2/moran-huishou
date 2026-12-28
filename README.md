# moran-huishou (蓦然回首)

**This plugin helps your agent catch its own mistakes and deviations by automatically detecting part of its second-order cognitive blind spots, a.k.a. "not knowing that one does not know".**

Your AI says it's done. Have a clone of it do the job again, and look at where the two disagree.

Claude Code plugin · needs Claude Code and Python 3.9+ (nothing else to install) · v4.2 · free for noncommercial use · [Try it](#try-it) · [中文](README.zh.md) · [Setup guide for your AI agent](AGENTS.md)

> **It's manual out of the box.** In our own studio we run it automatically, but that burns extra quota. So a fresh install does nothing until you type a command, and you can [switch it to automatic](#run-it-automatically) when you want to.

## The problem

Claude finishes a long task and tells you everything checks out. You open the file and a total is wrong. You ask it to double-check. It takes a look and says it's fine.

A wrong answer arrives in the same confident tone as a right one, so you can't tell which parts need your attention. You end up checking all of it, or none of it.

## What this does

Put `start` in front of your task, and the plugin forks your session before any work happens. The clone knows everything your session knows at that moment, and then it waits. Your session does the job as usual.

When a stretch of work is done, your session calls the clone itself. The clone gets your original messages, word for word, and does the whole job again while your session reviews its own work. You hear back once the two have been compared. You don't have to sit in the middle, though you can ask for a check at any time.

```mermaid
flowchart LR
    A["You give the task"] --> B["Clone is forked and waits"]
    A --> C["Session does the work"]
    B --> D["Clone redoes it from your words"]
    C --> D
    C --> E["Session checks itself"]
    D --> F["Findings merged, each one verified"]
    E --> F
    F --> G["Mistakes fixed and reported to you"]
```

The clone isn't grading. It reopens the files, works the numbers out again and comes back with its own result. Where the two differ is where to look. Your session verifies each of those points, fixes what was really wrong and tells you about it.

This is the session's reply in a small test. After it had written `summary.md`, we changed 180 to 225 behind its back, then asked for a check. (Version 4.2; the text is exactly as it came, set as an image.)

![The session's reply after a check: one error fixed, east showed 225 and now shows 180. The clone and the session both found it.](docs/images/check.png)

In an earlier test, on version 4.0, we did the same to a longer summary. This was the first thing the clone reported:

> **East paid total in the file is wrong.** `summary.md:7` says $12,903, but the correct figure is 12,203. […] The reply reported $12,203 for east while the file on disk says $12,903.

It also called out a sentence that claimed more than the data showed. We hadn't planted that one.

## What we've seen

We used it for 13 days in December 2026, with a few breaks, on our studio's everyday work: planning, writing, code, file cleanup, experiments.

- We logged **76** entries, and **65** of them include at least one confirmed mistake.
- **167** mistakes were confirmed in all, large and small.

A few of them:

- Claude said a background job was running. It had failed on the first try.
- An instruction meant for one task was being applied to another. The clone caught it while it was still a plan.
- A usage report had counted some records twice.

These numbers come from version 4.0 of our in-house setup. The plugin is a rewrite of it and has only been run on small test projects so far. The session confirmed each mistake itself; nobody outside the studio judged them. [Data and method](docs/ANALYSIS.md)

## Try it

It is designed for Claude and runs in Claude Code. Our main sessions mostly run on Claude Opus 5.5. Other models and tools should be able to use it too: have your agent read our docs and build it on your machine. We wrote a guide for agents: [AGENTS.md](AGENTS.md).

You need [Claude Code](https://code.claude.com/docs) and Python 3.9+, with both `claude` and `python` available in your terminal. There is nothing else to install.

```
/plugin marketplace add lichaowu-2/moran-huishou
/plugin install moran-huishou@moran-huishou
```

Give your task on the same line as `start`, so the clone is made before any work happens:

```
/moran-huishou:start Summarize sales.csv by region in summary.md
```

If Claude has to read a lot first, let it finish reading, run `/moran-huishou:start` on its own, then tell it to go ahead.

When a piece of work is finished, Claude normally runs the check on its own. If it doesn't, or you want one right away:

```
/moran-huishou:check
```

The check runs in the background while your session reviews its own work. On a small project it took about half a minute; bigger jobs take longer. The same clone then waits for the next piece.

It pays off most right before something you can't easily undo, before you hand work over, and before you clear the session.

Only have `python3`, or trouble installing? Point your agent at [AGENTS.md](AGENTS.md) and let it fit the setup to your machine.

## Run it automatically

In automatic mode you never type `start`. You talk to Claude as usual; it forks the clone before it begins a piece of work and runs the check when it's done. There are two things to change.

**1. Turn it on.** Put this in `~/.moran-huishou/config.json`, creating the file if it isn't there:

```json
{ "auto": true }
```

**2. Allow the two skills.** Claude Code asks for permission when the session reaches for them by itself. To stop it asking, add these rules to `~/.claude/settings.json`. If you already have settings there, merge them in rather than replacing the file:

```json
{ "permissions": { "allow": ["Skill(moran-huishou:start)", "Skill(moran-huishou:check)"] } }
```

It takes effect with your next message, in every project. You can also hand this section to Claude and have it make the changes. To go back, set `auto` to `false`.

**This uses more quota.** In our small test it checked after each of two small tasks, and left a quick question in between alone. The session decides what counts as a piece of work, so it may check more than you'd like, or miss one. If you don't want a check this time, just say so.

**Automatic mode starts out the way we run it:** the clone uses the cheaper Sonnet at medium effort. To change that, set `model` or `effort`; whatever you set wins. See [Settings](#settings).

## Why not just…

**…ask it to double-check?** We think it mostly rereads its work along the same path that led to the mistake. The clone split off before that path began. It does get to read what the session said and did, but it still has to produce a result of its own. That's our reasoning; we haven't tested the two side by side.

**…write tests?** Do. If you can state a rule, a test will enforce it faster and more reliably than any model. But a rule only covers what you thought of in advance. No linter will tell you that Claude quietly narrowed your request, that "all files" was really "the files I opened", or that last week's notes no longer hold.

We went down that road first, with over a month spent on programs that watched the session and tried to flag the moment it went wrong. They never got good at saying which statement was the wrong one. What worked was a person saying "that's not right". The clone stands in for that person.

Use tests for what you can write a rule for, and the clone for the rest.

## Before you rely on it

- **It costs extra.** The clone is a second session doing real work on your quota. Checking in batches with a cheaper model added about 16% for us. Running a check after every message on the same model added about 56%, measured on a single stretch. We recommend checking in batches. The clone uses your default model unless you set `model` to a cheaper one. Both figures are from 4.0 and based on API prices; subscription quota may be counted differently. In 4.2 your session also reviews itself, which adds more; we haven't measured how much.
- **It misses things.** In a blind test, one pass by the clone found about 13% of the known mistakes, or 20% once the prompt named two kinds to look for. That gain comes from four stretches of work and could be chance. A clean check is a good sign, not proof. That was 4.0 with our Chinese prompts; neither 4.2 nor the English prompts in this plugin have been tested that way.
- **It can be wrong.** In those 13 days the clone itself was wrong at least 30 times. Your session has to verify each finding before acting on it.
- **It can't touch your project.** By default the clone only reads, searches, and writes inside its own folder. That also means it can't run commands or tests unless you allow it in the settings.
- **Its records are plain text.** Everything is kept in `~/.moran-huishou/`, including your messages and the commands that were run. A password inside a command is saved too. The records are in `sessions/` inside that folder; you can delete them when no clone is waiting.
- **It has only been tested on Windows** with Claude Code 2.1.355. macOS, Linux and other CLIs are untested.

[All limits and details](docs/LIMITS.md)

## Settings

All optional, in `~/.moran-huishou/config.json`:

| Key | Default | Meaning |
|---|---|---|
| `auto` | `false` | `true` turns on [automatic mode](#run-it-automatically). Uses more quota. |
| `model` | `""` | Model for the clone. Empty means your default, or `sonnet` in automatic mode. We use a cheaper one than the main session. |
| `effort` | `""` | Effort level for the clone. Empty means the default, or `medium` in automatic mode. |
| `tools` | Read, Grep, Glob, Write, Edit | Built-in tools the clone has. |
| `allow` | `[]` | Extra permission rules. To let it run tests, add `"Bash"` to `tools` and `"Bash(npm test *)"` here. Once it has a shell, it could change files in your project. |
| `timeout_minutes` | `30` | Limit for one answer. |
| `remind_after_chars` | `0` | Show a reminder once this much new text has built up. `0` is off. |

For example: `{"model": "sonnet"}`.

`/moran-huishou:stats` shows what your checks have found so far. To uninstall, run `/plugin uninstall moran-huishou@moran-huishou`.

## Make it yours

- [Adapting it](docs/ADAPTING.md): four things to keep, everything else is fair game.
- [AGENTS.md](AGENTS.md): written for AI agents, including how to rebuild this on another tool.
- [Glossary](docs/GLOSSARY.md): read this before translating anything.
- [Changelog](CHANGELOG.md)

The name (say *mò rán huí shǒu*) is from a poem by Xin Qiji, about 800 years old. Someone searches the crowd a thousand times, then suddenly turns around, and there she is.

This is how we work in our own studio, shared in case it helps you. Updates will be rare and we don't take pull requests. Fork it and change what you like.

## License

Copyright (c) 2026 LICHAOWU. [PolyForm Noncommercial 1.0.0](LICENSE). Use, change and share it for any noncommercial purpose, keeping the license text and the Required Notice line. Commercial use is not covered.

For a commercial license or consulting, write to lichaowu.contact@gmail.com.
