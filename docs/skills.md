# All skills

Every skill and kit, by group. For aliases, see [Slash commands](commands.md).

## Build

| Skill | Command | What it does |
|---|---|---|
| [stack-backend](../skills/stack-backend/) | `/api` | API conventions and tests: tenant isolation, one transaction per request, races held by locks, reviewed migrations, run with `uv` |
| [stack-web](../skills/stack-web/) | `/web` | Vite and Vite+ front ends: one API client, typed routes, server and client state, schema forms, accessibility |
| [stack-native](../skills/stack-native/) | `/native` | React Native on Expo: Expo Router, secure token storage, and an offline-first SQLite database with sync |
| [stack-cli](../skills/stack-cli/) | `/cli` | CLIs, scripts, installers and infrastructure: safe re-runs, dry runs, honest exit codes, tests in a throwaway `HOME` |
| [stack-container](../skills/stack-container/) | `/docker` | Dockerfiles and compose: small images, no secrets in layers, non-root, digest pins, checked by `check_dockerfile.py` |
| [wire-api](../skills/wire-api/) | `/wire` | Wire a screen to an endpoint in five steps: read the contract, share types, key queries, move the tracker row |
| [seedbed](../skills/seedbed/) | `/seed` | Idempotent seed data for every feature, dated from today with made-up people, checked against `seedbed.toml` |

## Break & Test

| Skill | Command | What it does |
|---|---|---|
| [harden](../skills/harden/) | `/harden` | Write the test first, then attack the code with hostile input, other tenants, races and replays. Every flaw becomes a failing test. |
| [bug-sweep](../skills/bug-sweep/) | `/sweep` | Review new commits or sweep a branch for leaks, races and permission gaps, and reproduce each finding before reporting it |
| [load-sim](../skills/load-sim/) | `/load` | Simulate many tenants of real traffic, with cross-tenant probes and thresholds that pass or fail the run |
| [perf-watch](../skills/perf-watch/) | `/perf` | Collect latency, slow and N+1 queries, pool, CPU and memory while a load run goes, written to `stats.md` |
| [suit-up](../skills/suit-up/) | `/suit`, `/ui` | Suit Up: measure every page of a web front end at desktop and phone widths, then fix its layout, responsive, accessibility and interaction bugs |
| [triage-report](../skills/triage-report/) | `/triage` | Turn a sweep or load run into one severity-ranked report with evidence, repro steps and a fix per issue |
| [ship-check](../skills/ship-check/) | `/ship` | Read-only launch audit against a checklist. An item counts as done only with a real file path. |

## Docs & Flow

| Skill | Command | What it does |
|---|---|---|
| [docsync](../skills/docsync/) | `/docs` | The docs contract: changelog, spec and tracker change with the code, enforced by `check_docs.py` and git hooks |
| [feature-map](../skills/feature-map/) | `/fmap` | One map of every feature, its tier and how much is built, kept in step with the pricing page |
| [open-loops](../skills/open-loops/) | `/loops` | A register of open questions, each anchored to the code it rests on and flagged when that code changes |
| [handoff](../skills/handoff/) | `/handoff` | Shared memory between sessions in `HANDOFF.md`: read it at the start, log one row at the end |
| [ketchup](../skills/ketchup/) | `/ketchup` | Catch up on a thread or branch: what changed, whether the work is still needed, and every call waiting on you |
| [clean-slate](../skills/clean-slate/) | `/clean` | Clean Slate: free disk space without losing work. It finds what fills the disk, proves each folder is saved elsewhere and unused, and clears what you agree to, on any of your machines |
| [shipkit-feedback](../skills/shipkit-feedback/) | `/skillfix` | Turn a lesson from real work into a generic shipkit issue or pull request, kept out of the project's commits |
| [switchboard](../skills/switchboard/) | `/sb` | The router: picks skills from commands, phrases and changed files, and runs as a hook on every message |
| [profile](../skills/profile/) | `/profile` | Detect what the project is (SaaS, CLI, library and more) and write `shipkit.toml`, so skills run only what fits |

## Agents

`fanout` runs the agents and, in T3 Code, `t3-cerebro` picks the model for each one. `crucible` and
`moonshot` build on both, and `agent-sandbox` can isolate any of them. `crucible`, `moonshot` and `agent-sandbox` run
only when you ask.

| Skill | Command | What it does |
|---|---|---|
| [fanout](../skills/fanout/) | `/fanout` | Run several agents at once, each in its own worktree, and land their branches one at a time |
| [agent-sandbox](../skills/agent-sandbox/) | `/sbx` | Run coding agents without approval prompts inside Docker Sandbox microVMs, with files, keys and network locked down |
| [crucible](../skills/crucible/) | `/crucible` | Multi-agent build: evals first, parallel builders, a separate verifier and judge, three retries, each lesson kept as a rule |
| [t3-cerebro](../skills/t3-cerebro/) | `/cerebro` | Pick the provider, model and effort for each T3 Code subagent from quota, researched scores and your own results |
| [moonshot](../skills/moonshot/) | `/moonshot` | Long runs toward a hard numeric target, benchmark first, distilled into small pull requests that each keep their gain |

## Kits

A kit runs a group in order and skips what does not apply. [How kits decide](kits.md).

| Kit | Command | What it runs |
|---|---|---|
| [kit-build](../skills/kit-build/) | `/build` | `handoff` and `open-loops`, then only the stack skills the work touches. A stack's failing tests stop the kit. |
| [kit-break](../skills/kit-break/) | `/break` | `quick`: harden, sweep, Suit Up, triage. `full` adds load and perf stats. `launch` adds the launch audit. |
| [kit-flow](../skills/kit-flow/) | `/flow` | Close a session with docs, feature map, open questions and a handoff row. `/flow start` opens the next. |
| [kit-feature](../skills/kit-feature/) | `/feature` | A feature from request to recorded: `/build`, then `/break`, then `/flow` |
| [autopilot](../skills/autopilot/) | `/shipkit` | Say "run shipkit". It reads the repo, runs what fits now and says what it skipped and why. |
