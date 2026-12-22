---
name: crucible
description: "The Crucible: an opt-in multi-agent Build and Verify run for a large ask. The orchestrator splits it into independent tasks and writes the evals and the verifier's brief before any worker starts; workers build in parallel in their own worktrees (fanout); a separate verifier and a judge gate every task, which is retried from a failure report (three attempts, then escalate); each lesson becomes a rule. Run only when the user asks for it by name ('/crucible', 'crucible', 'build and verify', 'run the multi-agent workflow'). The autopilot and the kits never start it."
---

# Crucible

Build in parallel, verify independently, judge against evals, and write down every lesson so the same
mistake is not made twice. The parallel building and landing is `fanout`'s job; this skill adds the
gate around it. `$SK` is the skills folder this skill is installed in.

**Opt-in only.** It spawns several agents and costs far more than one agent working. Use it for an
ask with two or more independent parts. For one contained change, run the stack skill directly.

## 0. Frame

Write these in a few lines before anything else:

- **The goal** in your own words, and the **constraints** (APIs to use or avoid, compatibility,
  performance). If the ask can be read two ways, name both and ask; do not pick one silently.
- **Definition of done** as checks: `<outcome> -> verify: <the command or test that proves it>`.
- **The smallest change** that meets it. Subtract before you add.

## 1. Define done before any worker starts

The eval suite is written first, so "done" does not depend on the implementation. Save it at
`.crucible/<run>/evals.md` (add `.crucible/` to `.gitignore`), with one section per category:

1. **Correctness**: does it do what the goal asked, checked by a command.
2. **Edge cases**: empty, null, boundary and invalid input; failure modes.
3. **End to end**: the whole user flow, on the real artifact, not only unit tests.
4. **Regression**: the existing suite and the checks of the areas it touches.
5. **Quality**: no leftover debug code, no dead code, the diff is no larger than the brief.

Record the gate in that file: correctness and end-to-end must all pass, no critical edge-case or
regression failure, and a judge score of at least **95%** unless the project's `shipkit.toml` sets
another number. Name the verifier's commands in the same file.

Never weaken an eval to make it pass. If an eval is wrong, stop and ask the human to approve the
change first.

## 2. Plan the tasks

Run the planner as `fanout` does: `$F new <run>`, one task per independent unit in
`.fanout/<run>/plan.json`, then `$F check <run>` until it reports no errors. Tasks that share files
are not parallel: merge them, or stack one on the other (`stack_on`). Shared code (a common module,
config, the router registry) is a task of its own that runs first, alone.

Each task gets a brief (`$F brief <run> <task>`) with these fields, and a task whose acceptance
criteria cannot be written is not ready to delegate:

```md
## Task: <short title>
- **Goal:** <one sentence: what done looks like>
- **Context:** <files, patterns, prior decisions>
- **Scope:** <paths in scope; what is explicitly out of scope>
- **Constraints:** <APIs, performance, compatibility>
- **Acceptance criteria:** <checkable conditions>
- **Tests to run:** <exact commands>
```

## 3. Build

One worker per task, in its own worktree (`$F start <run> <task>`). Each worker:

- implements only its brief, and follows the repository's conventions (the matching stack skill);
- writes or updates the tests for its change, seeing each new test fail first;
- reports what changed (files), how it was tested (commands and their output), and any assumption or
  open question;
- stops and reports a blocker instead of guessing.

A worker never grades its own work and never reads another worker's branch to copy it.

## 4. Verify (a different agent from the builder)

Start a **fresh** verifier for each finished task, briefed with the task spec and the evals, not with
the worker's summary. It runs the checks from the brief and the verifier commands, then the
verification checklist: every acceptance criterion; the existing suite; new tests that cover the
change; the end-to-end flow; empty, null, boundary and invalid input; error states; no leftover debug
code; a minimal diff. It writes one report:

```md
## Verification: <task title>
- **Result:** PASS / FAIL
- **Checks run:** <commands and outcomes>
- **Failures:** <expected vs actual, and the steps to reproduce>
- **Notes:** <risks, follow-ups>
```

A FAIL goes back to the worker as a retry (section 6). Only PASS moves on.

## 5. Judge (never edits)

After the landed branch passes its checks, a **fresh judge** scores the whole solution against
`evals.md`: each criterion pass or fail with evidence, an overall score, and the failing criteria. The
judge reads and runs; it changes no code. The solution moves on only when the gate in section 1 is met.
Below the gate, return to section 3 with the failing criteria.

If no reviewer from a different agent or model family can run, the gate stays closed and the run says
`BLOCKED: independent review`. Your own check and passing tests are not the judge's verdict.
In T3 Code, `t3-cerebro` finds one with quota (`pick --task hard --not-family <the builder's>`).

## 6. Retry rules

- A retry is a fresh worker with the original brief, the verifier's failure report as the new
  information, and the previous branch. Never re-prompt the same approach without new information.
- After **three failed attempts** on one task, stop that task and report to the human: what was tried,
  what failed, and the suspected cause. Other tasks continue.

## 7. Land and review

Land tasks one at a time with `$F land <run> <task> --full`, in wave order. The human reviews the
judge-passed output only, and approves the merge. Nothing merges because it looks right.

## 8. Remember

After each task, pass or fail, write the lesson as a rule, with its date and cause, in the project's
`AGENTS.md` or `CLAUDE.md`. A rule is an action: "run X before Y", not "be careful". If a lesson is
generic and would help every project that uses shipkit, file it with `shipkit-feedback` as well. Never
write project details into shipkit. Remove rules that turn out to be wrong.

## 9. Report

One table with a row per task: task, verifier result, retries, and whether it landed. Then the judge's
score against the gate, the failing criteria if any, the rules written, and the open decisions for the
human. For each step that did not run, say why (for example `BLOCKED: independent review`). End with a
dispatch ledger: one line per delegated agent, with its role and the model it ran on.
