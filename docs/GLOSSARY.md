# Glossary for translators / 术语表

For anyone, human or AI, who puts this project into another language.
给把这个项目翻成别的语言的人和 AI 看。

## Rules / 规矩

1. **Never translate anything in the first table.** 第一张表里的，一个字都不翻；繁体字形「驀然回首」是唯一例外。
2. For the second table, translate the **meaning**, not the English word. Choose one word in your language and use it everywhere. 第二张表照意思翻，选定一个词，从头用到尾。
3. The first time a term from the second table appears, put the English in brackets after it. 第一次出现时，后面括号里带上英文。
4. Write for readers of your language. The Chinese and English READMEs were written separately and are not translations of each other. Use either as your source. 中英文说明书是分开写的，不是互译，拿哪份当底都行。
5. Numbers, their conditions and "not tested" notes must survive. Do not make a claim stronger. 数字、数字的前提、「没试过」都要留着，不许说得更满。

## Do not translate / 不翻

| Keep as is | What it is |
|---|---|
| **moran-huishou** | The product name, always in lower case with a hyphen. Never replace it with a translation such as "Sudden Look Back" |
| **蓦然回首** | The product name in Chinese characters. Keep the characters next to the Latin name at the first mention. In Traditional Chinese: 驀然回首. Every language shows both names. Japanese also keeps the characters 蓦然回首 as they are |
| **LICHAOWU** | The author. Do not split it or change its order |
| **Claude Code**, **Claude**, **Python** | Product names |
| `/moran-huishou:start`, `/moran-huishou:check`, `/moran-huishou:stats` | Commands |
| `start`, `round`, `collect`, `reply`, `log`, `status` | Program commands |
| `auto`, `model`, `effort`, `tools`, `allow`, `timeout_minutes`, `remind_after_chars` | Setting names |
| `lichaowu-2/moran-huishou`, `lichaowu.contact@gmail.com` | The repository and the contact address |
| File names, paths, and anything in code formatting | **Exception:** do translate the labels inside the Mermaid diagram, and the sample task after `/moran-huishou:start`. For the quoted finding, give a translation and say that the original was in English |
| **PolyForm Noncommercial 1.0.0**, `Required Notice` | The license. Only the English text is binding |

You may add the meaning of the name once, as an explanation: it is a line by the Song dynasty poet Xin Qiji about searching a crowd a thousand times, then suddenly turning around and finding the person there.

## Translate by meaning / 照意思翻

| English | 中文 | What it means here | Do not confuse with |
|---|---|---|---|
| clone | 分身 | A copy of the running session, made before the work starts, with everything the session knew at that moment | A copy of a repository (`git clone`), a biological clone, or a "sub-agent" that starts with an empty context |
| fork (a session) | 分出 | To make that copy | Forking a repository on GitHub, or a fork in a road. The one exception is "Fork it and change what you like" near the end of the README, which does mean GitHub |
| main session, your session | 主会话、会话 | The conversation the user is working in | A login session, a web session, a meeting |
| redo | 重做一遍 | To do the whole job again and produce a result of one's own | Review, proofread, the opposite of "undo" |
| self-check | 自查 | The main session checking its own work while the clone redoes it | A unit test, an automated check |
| check (`/moran-huishou:check`) | 检查 | The whole step: redo, self-check, merge, fix | Only looking something over |
| automatic mode | 自动版、自动模式 | The session starts the clone and checks on its own, because the user turned on `auto` | Claude Code's own "auto mode", which is about permissions |
| merge | 合并 | To put the two lists of findings together and verify each point once | `git merge` |
| the user's own words | 你的原话 | The user's messages, complete and unedited | A summary, a paraphrase, "in other words". Japanese 原話 means something else |
| turn, message | 你说一句 | One message from the user and the answer to it | A round |
| entry | 一条记录 | One line in the log of checks. It may cover several rounds | Bookkeeping, an entrance |
| in batches | 攒一批 | To check once after several messages, not after each one | Batch processing, batch files |
| round | 一轮 | One pass from handing over to merging | A round of a game, rounding a number |
| stretch of work | 一段活 | What was done since the last check | Physical stretching |
| wait | 等着 | The clone does nothing until it is called. No process is running | Running in the background |
| known mistake | 已知错误 | In the blind test: a mistake that two judges had both confirmed | A "known issue" in software |
| blind test | 盲测 | Answers were graded without showing which prompt had produced them | A test for blind users |
| quota | 额度 | The usage allowance of the user's Claude plan | Money, a sales target |
| effort | 思考档位 | How much the model thinks before it answers | Human effort, difficulty |
| cheaper model | 便宜一档的模型 | A model that costs less per token | A bad model |
| clear the session | 清空会话 | To empty the conversation and start over in the same session | Deleting the session |
| false alarm | 误报 | A reported mistake that was not one | A security alarm |
| plain text | 明文 | Stored unencrypted and readable by anyone with the file | "Plain" in the sense of simple. Japanese: 平文, not 明文 |

Languages with grammatical gender: the clone is a program. Use whatever is natural for "session" or "copy" in your language. The Chinese text says 她 for the clone; that is our habit and need not be carried over.
有语法性别的语言，照本语言里「会话」「副本」的习惯走。中文用「她」是我们自己的习惯，不必带过去。
