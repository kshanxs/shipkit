---
name: moonshot
description: "Run a long, ambitious agent task toward a hard numeric target (a payload 80% smaller, a binary half the size, a path five to ten times faster, a test suite purged of flaky and low-signal tests) without optimizing the wrong number or merging an unreviewable diff: build the benchmark that reproduces the real symptom first, state exit criteria as numbers, start autonomy on low-risk work, hand a stalled run to another model family or a council, and distill the exploratory branch into small production pull requests. Use when the user sets an aggressive performance, size or cleanup target, when an agent stops after a small gain or calls a target impossible, when recurring agent failures should become evals, when a huge exploratory branch must become mergeable, and when the user says 'moonshot', 'go big', 'be ambitious', '10x', 'halve the size', 'purge the tests', 'distill this PR' or 'keep going until'."
---

# Moonshot

Applies to any project, for work whose goal is a number far from today's. It decides how the run is
framed, measured and landed; the stack skills still decide how the code is written.

## The rules

| Rule | What it means |
|---|---|
| No benchmark, no run | A long autonomous loop starts only after a command can measure the exact target and print the number. No command, no moonshot: build it first |
| Measure the symptom | Benchmark the path the user actually complains about (a warm resume, the third page load, the largest real account), not the easiest one to measure. A run tuned to the wrong benchmark finds nothing and concludes the goal is impossible |
| Prove, then ship | An exploratory run proves a win exists. It is not the pull request. The pull requests come from the distillation pass |
| Bold, with pushback | Say plainly that the run may rethink or throw away the current design. Also ask for the trade-offs of a radical change before committing to it, and narrow the scope when they do not pay |

## 1. Build the harness first

1. Ask what the agent cannot yet run or see: a benchmark, a simulator, a headless browser, a profiler,
   or a sanitized snapshot of real data at real size. Build what is missing.
2. Write one command that reproduces the reported symptom and prints the target metric. Record the
   baseline (median of several runs, with the machine and commit) before any change.
   For an API under load, load-sim drives the traffic and perf-watch collects the numbers.
3. Check that the number moves for the reason you think: a deliberate slowdown should show up in it.
4. When the goal is an agent's own behaviour, collect the past failures (transcripts, bug reports),
   search the history for more of the same kind, and turn them into evals that fail today.

## 2. State the exit as numbers

Replace "make it faster" with a stop condition a command can check, for example:

- "Iterate until the default page payload is under 300 KB on every one of the real test fixtures."
- "Stop when the binary is half the baseline size and throughput beats the reference benchmark."

Write the guard rails beside it: the tests that must stay green and the numbers that must not get
worse (memory, error rate, accessibility checks). Tell the agent to keep going until every number
passes and to report the measured number at each step, not a feeling of progress. A run that stops
after a 10 to 20% gain was told "improve", not "reach".

When the number is "these named tests pass", score them from a report, not from the command line:
pytest given a node id that does not exist yet (a test the agent has still to write) stops with
"not found" (exit 4) and runs none of them, so every target counts as failing. Run the files,
write `--junitxml`, and match test names in it. Under pytest-xdist, the junit `classname` can lose
the module for tests outside the rootdir, so match its trailing class and the test name rather
than the whole dotted path.

## 3. Start autonomy on low-risk work

In a new repository or with a new agent setup, prove the loop on work no user sees, such as a test purge:

1. Write the deletion criteria: tests that wait on real timers and flake, tests that repeat what the
   type checker already proves, tests that assert trivial markup or getters.
2. Sort the candidates into groups by criterion, then give each group to its own agent (fanout).
3. Accept the result only with a green suite, a measured faster run time, and a summary listing what
   was deleted under which criterion. Coverage of real behaviour must not drop (harden's test matrix
   shows which cases still need a test).

## 4. Break a plateau

When the agent stalls or declares the target impossible:

- Hand the benchmark and the branch to a model from another family, allowed to build on the branch
  or start over. In T3 Code, `t3-cerebro` finds one with quota (`pick --task hard --not-family <the
  stalled model's>`). After a breakthrough, find out why the first run stalled; it is usually the benchmark.
- For cuts where judgment matters (what to delete, what quality loss is acceptable), run a council:
  several agents or models each propose cuts, and independent reviewers score each proposal against
  criteria written down before the run.

## 5. Distill the exploratory branch

A run that hits the target with thousands of changed lines has proved the target is reachable. That
branch does not get merged.

1. Give the exploratory branch and its benchmark results to a fresh session.
2. Ask it to rank the changes by gain per line and re-implement the best ones as small, separate pull
   requests, each with its own tests. A few of them usually carry most of the gain.
3. Measure each pull request on its own against the same benchmark, and merge only the ones whose
   number holds.
4. Keep the exploratory branch, unmerged, as the record of what was tried.

## Done means

- Every claimed gain has before and after numbers from the benchmark that reproduces the symptom,
  with the commits and machine they were measured on.
- Every merged pull request is small, readable and has no exploratory dead code.
- Tests or evals built from real data or real past failures guard each gain against regression.
- The report (triage-report for findings, or the pull request bodies) says what was tried and failed.

## Watch out

- **The wrong metric.** Cold start measured when users complain about warm resume: hours lost and a
  false "impossible".
- **Merging the spike.** A green benchmark does not make a sprawling diff mergeable. Always distill.
- **Stopping early.** Without a hard threshold the agent stops at the first modest win.
- **Ambition without pushback.** "Boil the ocean" with no request for trade-offs buys a rewrite where
  a targeted fix would have done.
