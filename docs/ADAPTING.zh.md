# 怎么改成你自己的

想法很小：开工前分出一个分身，让她照用户的原话把活重做一遍，会话同时自查，再把两边找到的合起来。程序只管在两个会话之间递东西，你想改的多半在提示词里。

## 这四条别动

少了哪一条，它都会变成普通的复查：

1. **开工之前就分出来。** 干完再分，分身已经带着会话的看法了。
2. **整件事重做一遍。** 会话的结果她看得到，但她的任务是用户说的话。只给答案挑错，就只会看答案指着的地方。
3. **自己那份写完之前，两边都不看对方的。** 不然两份会互相带着走。会话交了自查，`collect` 才给出她的结果。
4. **用户的原话一字不改，全部给她。** 会话写的摘要，会带着会话自己的误解。截短也一样：为了省额度砍掉的，可能正好是关键的那句。

## 东西在哪

| 想改什么 | 看哪里 |
|---|---|
| 她待命时听到的话、她的边界 | `prompts/wait.md` |
| 她怎么重做、写回来什么 | `prompts/redo.md` |
| 她多盯哪类错 | `prompts/redo.md` 里 "Look hardest" 下面两条 |
| 会话怎么自查、两份怎么合并 | `skills/check/SKILL.md` |
| 有分歧怎么谈 | `prompts/reply.md`、`skills/check/SKILL.md` |
| 自动版里会话听到的话、什么时候该查 | `prompts/auto_start.md`、`prompts/auto_check.md` |
| 自动开关、模型、工具、时限 | `~/.moran-huishou/config.json` |
| 怎么读会话记录 | `scripts/moran_huishou.py` 里 "reading the transcript" 一段 |
| 怎么启动分身、她能写哪里 | 同一个文件的 `ask` 和 `cmd_hook_guard` |

程序会填的空：`redo` 有 `{round}`、`{round_dir}`、`{main_result}`、`{words}`；`reply` 有 `{round}`、`{opinion}`。

## 一轮是怎么走的

1. `start` 记下叫分身的那句话在哪（任务可能也写在那句里）。只打了命令、没写别的，就记它前面用户最近说的一句。然后分出分身，她回一句 "Waiting"。
2. `round` 从那个位置往后读，取出用户的原话、会话的回答、它写过的文件和跑过的命令，写成 `0_user_words.md` 和 `main_result.md`。会话把这一步放在后台跑。
3. 两份一起交给分身，她读完，一遍做完整件事，结果是 `1_clone_result.md`。这一步要是失败，再跑一次 `round`，这一轮从头重做。
4. 会话同时自查同一段，把找到的写进 `~/.moran-huishou/own/`。这个文件夹在项目外面，免得分身翻到，技能往里写不用你确认。`collect` 把文件收走，存成 `2_self_check.md`，等她做完，打出她的结果。自查没写或是空的，它就停下。
5. 会话把两份合并，每条只核一遍。要紧的地方还有分歧，可以来回谈一次：`3_main_view.md`、`4_clone_reply.md`。
6. `log` 往 `ledger.jsonl` 加一行，记下哪些是谁找到的。下一轮从这次读到的地方接着读，分身干活时用户新说的话就归下一轮。

## 你可能想改的

- **换成你自己的两类错。** 我们那两类是从自己的账里来的。先记几轮，看你的会话最常错在哪，再写进 `redo.md`。我们换过另外两类，误报变多了，所以改完要先试再信。
- **换到别的 AI 工具上。** 它要能做到三件事：分出一个会话、不开窗口接着跑它、会话记录读得到。要重写的有：`transcript`、"reading the transcript" 整段、`keeper`、`find_claude`、`run_claude`、`ask` 和三个钩子命令，`skills/`、`hooks/` 也要换掉。`is_start` 和 `start_offset` 要特别小心：它们靠 Claude Code 的 `<command-name>` 标签认出「叫分身」那句，没有这个标签，第一轮可能会漏掉任务。一步步怎么做见 [AGENTS.md](../AGENTS.md)。
- **让她能跑测试。** 看 README 里的 `tools` 和 `allow`。写入护栏管不到命令行。

测试各管什么：`Transcript` 管怎么读会话记录，`Flow` 管一轮的先后，`Together` 管分身干活时会话腾不腾得出手，`Guard` 管分身能写哪里，`Automatic` 管自动版的钩子。想在本机试自己的改动，用 `/plugin marketplace add <文件夹>` 从本地装，每次改完重启 Claude Code。

会话记录一行一个 JSON，用得到的几种长这样：

```
{"type":"user","origin":{"kind":"human"},"message":{"content":"fix it"}}
{"type":"user","toolUseResult":{"answers":{"Which one?":"The second"}},"message":{"content":[{"type":"tool_result"}]}}
{"type":"attachment","attachment":{"type":"queued_command","prompt":"typed while it worked","origin":{"kind":"human"}}}
{"type":"assistant","message":{"content":[{"type":"text","text":"Done."},{"type":"tool_use","name":"Edit","input":{"file_path":"a.md"}}]}}
```

改完跑一遍 `python tests/test_moran_huishou.py`。测试不会真的开分身，所以还要拿一个小项目，自己埋一个错，真跑一轮。
