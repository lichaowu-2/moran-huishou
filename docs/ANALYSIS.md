# What we measured, and what we did not

> The figures here were measured with the 4.0 way of working. 4.2 changed the order: the clone reads the session's result before it redoes the work, and the session checks itself at the same time. We do not have enough figures yet on what that changes. The text below describes 4.0.

This is a write-up of our own use, by the people who built the tool. It is not peer-reviewed. The per-round counts are in [`data/rounds.csv`](../data/rounds.csv). The work itself is private, so the text of the mistakes is not included.

## Summary

- Over 13 days, with some pauses, the clone was used on real work, and 76 log entries were kept. In 65 of them it led to at least one confirmed mistake by the main session, 167 in all. The main session did the confirming, so this is not independent.
- In a separate blind test on four stretches of real work, one clone found 4.4 of about 33 known mistakes per stretch (13%). Adding one sentence naming two kinds of mistake to look for raised that to 6.7 (20%), with almost no extra false alarms. The plugin ships with an English rewrite of that wording, which has not been tested itself.
- It costs about 16% extra when used in batches with a cheaper model.
- We have no control group, and we have not shown that redoing the work is the part that helps. We cannot say how much of this a plain "check your work" would have caught.

## The idea

Before this, we spent more than a month on a program that watched the session and tried to detect when it went wrong. It never became reliable at picking out the wrong sentence. What did work was a person saying "that's not right", after which the session could usually find the mistake itself.

A second attempt can stand in for that person. It needs three properties:

1. **Same starting line.** The clone is forked before the work, so it knows the background but not the path the session took.
2. **It does the work.** It does not grade an answer. It produces its own, and the differences show where to look.
3. **It works from the user's words.** A summary written by the session would carry the session's misreading along with it.

We have two guesses about why it helps. The clone can pass quickly over what it agrees with and spend its attention on the rest. And two runs of the same model differ, so the second sees things the first did not. We have not tested either one.

## Field log

10 to 22 December 2026. One studio, one user, one main session doing mixed work: planning, writing, code, file operations and running experiments. The main session was Claude Opus 5.5, later 5.6. In the first five rounds the clone was handed the session's result before it started; from the sixth it did its own attempt first. At first the clone followed every turn; later it checked batches and ran on a cheaper Claude model. It was paused for parts of the period, and some entries cover several turns.

| | Entries | Mistakes confirmed | Entries with at least one | Clone wrong |
|---|---|---|---|---|
| Following turns, 10–13 Dec | 56 | 112 | 47 | 18 |
| Later, 14–22 Dec | 20 | 55 | 18 | 12 |
| All | 76 | 167 | 65 | 30 |

How to read this:

- The main session judged its own mistakes after re-checking them. A session that has just been corrected may agree too easily, or not easily enough.
- Mistakes are counted alike whether they mattered or not. Many were small.
- "Clone wrong" is a lower bound. It was logged under changing headings, and not in every entry.
- `extra_points` in the data counts things the clone raised beyond mistakes. Some turned out to be done already, so we do not use that column as a result.

Typical mistakes it caught:

- Saying a background job was running when its first attempt had failed.
- Applying one of the user's instructions to a different task from the one it was about. This was caught while it was still a plan.
- Reporting a usage figure that counted some records twice.

## Blind test

We took four finished stretches of real work and restored the state each one started from; in two of them the clone also carried the stretch before. Clones (Claude Sonnet 5.6, medium effort) ran on them, 16 answers per wording. Each stretch had a pool of known mistakes, 133 in total, 18 of them serious. A mistake entered the pool only if two judges, both Claude models, each called it real. Answers were scored without labels showing which wording produced them. Pass marks were written down before the runs.

| Per stretch, average | Mistakes found | Serious ones | False alarms |
|---|---|---|---|
| Pool | 33 | 4.5 | – |
| Clone, plain wording | 4.4 | 1.5 | 0.4 |
| Clone, plus "numbers and scope" and "old records" | **6.7** | 1.8 | 0.5 |
| Clone, plus a different pair of focus areas | 6.1 | 1.3 | 2.2 |

The first added wording passed our main mark, and this plugin uses an English rewrite of it. The second found more but raised too many false alarms, so we dropped it.

Stretch by stretch, the chosen wording found 3.1, 0.2, 1.4 and 4.4 more mistakes than the plain one. All four went the same way, but they vary a lot: treating the four stretches as the sample, the average gain is 2.3 with a 95% interval of −0.6 to 5.2, so chance is not ruled out.

The stretches came from the same studio, the judges are models from the same family as the clone, and part of the pool came from test answers. Across all runs, the three wordings together found 67 of the 133 mistakes and missed the other 66 every time. The gain in serious mistakes is too small to rely on.

The prompts in this plugin are an English rewrite of the Chinese ones we tested, and the rewrite has not been put through this test.

## Cost

Measured from session logs, pricing each call at API rates and dividing what the clone spent by what the main session spent.

| Use | Extra cost | Sample |
|---|---|---|
| Every turn, same model as the main session | 56% | 1 stretch, 8 turns |
| Batches, cheaper model | 15.5% (pooled) | 30 stretches, December 21–24 |

The second row pools all the stretches; in the 26 where the clone made at least nine calls, the extra ran from 4% to 32%. The first row is a single stretch. Subscription quota may be counted differently. The program in this plugin is a rewrite of our internal setup, and we have only run it on small test projects, so your figure will differ.

## What would change our minds

- **A control.** Same tasks, same budget, with the main session simply told to re-check itself.
- **Outside judges.** People, or models from another family, deciding what counts as a mistake.
- **Other people's work.** Everything here comes from one studio.

If you try any of these, we would like to see the result, above all if it goes against ours.
