---
name: t3-cerebro
description: "Picks the provider, model and effort level for each T3 Code subagent before it starts: reads every provider's quota, compares researched scores per type of work (small edits, research, code, hard problems) with your own checked results and run times, and takes the cheapest choice that is good enough and has quota. T3 Code only. Use before any delegate_task call, when splitting work across Claude, Codex, Antigravity, Grok Build or Muse Code agents, after a child agent finishes or hits a usage limit, and when the user says '/cerebro', 'to me, my X-Men', 'which model should I use', 'which agent has quota' or 'check quota first'."
---

# T3 Cerebro

Find which agents are available and how strong each one is, then call the right one. It needs T3 Code:
the `t3` command and the `delegate_task` tool. Without them, say so and stop.

```bash
C="python3 $SK/t3-cerebro/scripts/cerebro.py"     # $SK: the skills folder this skill is installed in
```

## 1. Before you delegate

1. **The user named a provider or model.** Use it. Check `$C status` and tell them when its quota is
   low or used up, but never switch without their word.
2. **Name the task.** Split work that spans two classes.

   | Task | Work |
   |---|---|
   | `small` | Renames, formatting, typos, boilerplate, one lookup |
   | `research` | Reading a repository, web research, summarising logs or diffs |
   | `code` | Features, fixes with tests, refactors |
   | `hard` | Unknown root causes, architecture, security, races, independent review |

3. **Check the scores exist.** Call `orchestrator_capabilities` once per thread, then
   `$C missing <model ids it lists>`. For each id printed that you would consider using, research it
   once as [references/models.md](references/models.md) says. When the user is waiting on something
   small, skip this and choose from `$C status`.
4. **Pick.**

   ```bash
   $C pick --task code                      # cheapest good enough choice with quota
   $C pick --task code --prefer speed       # fastest good enough choice, when the user is waiting
   $C pick --task hard --not-family claude  # a reviewer from another model family than the builder's
   ```

5. **Delegate** with the printed `target`, and set `role` (`implementation`, `test`, `research`,
   `review` or `design`): the hook reads it. If `orchestrator_capabilities` does not list the model or
   says the provider cannot run a child task, take the next choice.

For several children, run `status` again between batches: each child spends quota from the same window.

## 2. After a child finishes

**Record only what was checked**: by tests you ran, a review, or the user. A child saying "done" is
not a result. Leave out a failure that was not the model's: a wrong brief, a missing tool, an outage.

```bash
$C record --task code --result pass --checked-by tests --effort high --thread <childThreadId>
```

`--thread` reads the model and the run time from T3. Do it as soon as the check is done. Use
`--tries 2` when the same model needed a second attempt.

**A child that hit a usage limit** gets `$C cooldown <providerInstanceId>`, no result, and a new pick.

## 3. Report

End with one line per child: task, provider and model with its effort, quota left, and the result.
Say when quota was unknown or no score was available.

## The hook

`$C hooks install --agent claude|codex|antigravity|grok` checks every `delegate_task` call before it
runs. It stays silent on a fine choice. It blocks one when the quota is used up, when low quota would
go to work that is not hard, or when the model scores below the bar for the task, and names a better
target. For the user's own choice, run the `allow` command it prints. Installing changes the user's
agent settings, so ask first. Muse Code does not document its hook format, so there this skill
starts from its description only.

If the hook itself fails, the call goes through unchecked.

## How it chooses

- The tightest window decides: 100% of a session is worth nothing with 0% of the week left. 5% or less
  is used up. 20% or less is low, unless the window is about to reset.
- A reading over an hour old, or none at all, is unknown, never full.
- Scores belong to a model and an effort level together. "High" on one model is not "high" on another,
  and each model version starts from its own research.
- The researched score counts as ten results, so your own results take over slowly and one bad run
  does not rule a model out.
- Time is the median of passed runs for that task, from three runs on. It never makes up for
  quality: it only orders choices that are already good enough. Long tasks take longer on any model,
  so read it as a hint.
