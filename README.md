<a id="top"></a>

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
  <img alt="shipkit" src="docs/assets/logo-light.svg" width="360">
</picture>

**Agent skills that build, break, document and hand off software, and get better with every project.**

[![CI](https://img.shields.io/github/actions/workflow/status/kshanxs/shipkit/test.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI&labelColor=1e293b)](https://github.com/kshanxs/shipkit/actions/workflows/test.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B%20stdlib-2563eb?style=for-the-badge&logo=python&logoColor=white&labelColor=1e293b)
[![MIT License](https://img.shields.io/github/license/kshanxs/shipkit?style=for-the-badge&color=0ea5e9&labelColor=1e293b)](LICENSE)

[Quick start](#quick-start) · [Skills](#skills) · [Docs](docs/README.md) · [Contributing](CONTRIBUTING.md)

<sub>T3 Code (recommended) · Claude Code · Codex · Antigravity · Grok Build · Muse Code</sub>

</div>

Coding agents are fast, and they forget. They skip the tenant check, ship without a test and leave
the changelog stale. shipkit gives them 27 skills, 4 kits and an autopilot that hold them to the
same rules every time. One `shipkit.toml` profile decides which rules apply to your project.

> Shipkit is mostly run on **T3 Code**, and we recommend using T3 Code for the full workflow,
> especially multi-provider subagent runs. It also works on its own in Claude Code,
> Codex, Antigravity, Grok Build and Muse Code.

```mermaid
flowchart LR
    ask(["/shipkit"]) --> route[Route] --> build[Build] --> brk[Break & Test] --> docs[Docs & Flow] --> learn[Learn]
    learn -.-> build

    classDef b fill:#1d4ed8,color:#fff,stroke:#1d4ed8
    classDef t fill:#b91c1c,color:#fff,stroke:#b91c1c
    classDef f fill:#047857,color:#fff,stroke:#047857
    classDef l fill:#6d28d9,color:#fff,stroke:#6d28d9
    class build b
    class brk t
    class docs f
    class learn l
```

Each change goes through the same loop. Lessons go back into the skills only if you opt in.
[How kits pick steps](docs/kits.md) · [How the skills hand off](docs/how_it_works.md)

## Quick start

```bash
git clone https://github.com/kshanxs/shipkit
./shipkit/install.sh path/to/your-project   # into one project
./shipkit/install.sh --global --hooks       # or once, for every project
```

Then tell your agent **"run shipkit"**. The autopilot reads the repository, runs the skills that fit
now and says what it skipped and why. Run `/profile` once to check what it detected about your
project. In Codex, Antigravity, Grok Build or Muse Code, write `@command` instead of `/command`.
[All install options](docs/install.md).

## Skills

### Build

| Skill | Command | What it does |
|---|---|---|
| [stack-backend](skills/stack-backend/) | `/api` | API conventions and tests: tenant isolation, one transaction per request, races held by locks, reviewed migrations, run with `uv` |
| [stack-web](skills/stack-web/) | `/web` | Vite and Vite+ front ends: one API client, typed routes, server and client state, schema forms, accessibility |
| [stack-native](skills/stack-native/) | `/native` | React Native on Expo: Expo Router, secure token storage, and an offline-first SQLite database with sync |
| [stack-cli](skills/stack-cli/) | `/cli` | CLIs, scripts, installers and infrastructure: safe re-runs, dry runs, honest exit codes, tests in a throwaway `HOME` |
| [stack-container](skills/stack-container/) | `/docker` | Dockerfiles and compose: small images, no secrets in layers, non-root, digest pins, checked by `check_dockerfile.py` |
| [wire-api](skills/wire-api/) | `/wire` | Wire a screen to an endpoint in five steps: read the contract, share types, key queries, move the tracker row |
| [seedbed](skills/seedbed/) | `/seed` | Idempotent seed data for every feature, dated from today with made-up people, checked against `seedbed.toml` |
| [fanout](skills/fanout/) | `/fanout` | Run several agents at once, each in its own worktree, and land their branches one at a time |

### Break & Test

| Skill | Command | What it does |
|---|---|---|
| [harden](skills/harden/) | `/harden` | Write the test first, then attack the code with hostile input, other tenants, races and replays. Every flaw becomes a failing test. |
| [bug-sweep](skills/bug-sweep/) | `/sweep` | Review new commits or sweep a branch for leaks, races and permission gaps, and reproduce each finding before reporting it |
| [load-sim](skills/load-sim/) | `/load` | Simulate many tenants of real traffic, with cross-tenant probes and thresholds that pass or fail the run |
| [perf-watch](skills/perf-watch/) | `/perf` | Collect latency, slow and N+1 queries, pool, CPU and memory while a load run goes, written to `stats.md` |
| [ui-sweep](skills/ui-sweep/) | `/ui` | Find and fix layout, responsive, accessibility and interaction bugs in a web front end |
| [triage-report](skills/triage-report/) | `/triage` | Turn a sweep or load run into one severity-ranked report with evidence, repro steps and a fix per issue |
| [ship-check](skills/ship-check/) | `/ship` | Read-only launch audit against a checklist. An item counts as done only with a real file path. |

### Docs & Flow

| Skill | Command | What it does |
|---|---|---|
| [docsync](skills/docsync/) | `/docs` | The docs contract: changelog, spec and tracker change with the code, enforced by `check_docs.py` and git hooks |
| [feature-map](skills/feature-map/) | `/fmap` | One map of every feature, its tier and how much is built, kept in step with the pricing page |
| [open-loops](skills/open-loops/) | `/loops` | A register of open questions, each anchored to the code it rests on and flagged when that code changes |
| [handoff](skills/handoff/) | `/handoff` | Shared memory between sessions in `HANDOFF.md`: read it at the start, log one row at the end |
| [ketchup](skills/ketchup/) | `/ketchup` | Catch up on a thread or branch: what changed, whether the work is still needed, and every call waiting on you |
| [shipkit-feedback](skills/shipkit-feedback/) | `/skillfix` | Turn a lesson from real work into a generic shipkit issue or pull request, kept out of the project's commits |
| [switchboard](skills/switchboard/) | `/sb` | The router: picks skills from commands, phrases and changed files, and runs as a hook on every message |
| [profile](skills/profile/) | `/profile` | Detect what the project is (SaaS, CLI, library and more) and write `shipkit.toml`, so skills run only what fits |

### Agents

The autopilot never starts these. `t3-cerebro` starts when an agent delegates work in T3 Code; the
others only when you ask.

| Skill | Command | What it does |
|---|---|---|
| [agent-sandbox](skills/agent-sandbox/) | `/sbx` | Run coding agents without approval prompts inside Docker Sandbox microVMs, with files, keys and network locked down |
| [crucible](skills/crucible/) | `/crucible` | Multi-agent build: evals first, parallel builders, a separate verifier and judge, three retries, each lesson kept as a rule |
| [t3-cerebro](skills/t3-cerebro/) | `/cerebro` | Pick the provider, model and effort for each T3 Code subagent from quota, researched scores and your own results |
| [moonshot](skills/moonshot/) | `/moonshot` | Long runs toward a hard numeric target, benchmark first, distilled into small pull requests that each keep their gain |

### Kits

A kit runs a group in order and skips what does not apply. [How kits decide](docs/kits.md).

| Kit | Command | What it runs |
|---|---|---|
| [kit-build](skills/kit-build/) | `/build` | `handoff` and `open-loops`, then only the stack skills the work touches. A stack's failing tests stop the kit. |
| [kit-break](skills/kit-break/) | `/break` | `quick`: harden, sweep, UI sweep, triage. `full` adds load and perf stats. `launch` adds the launch audit. |
| [kit-flow](skills/kit-flow/) | `/flow` | Close a session with docs, feature map, open questions and a handoff row. `/flow start` opens the next. |
| [kit-feature](skills/kit-feature/) | `/feature` | A feature from request to recorded: `/build`, then `/break`, then `/flow` |
| [autopilot](skills/autopilot/) | `/shipkit` | Say "run shipkit". It reads the repo, runs what fits now and says what it skipped and why. |

## It learns from your work

At the end of a session, the agent notes where a skill misled it and drafts a generic lesson on your
machine. Drafts are scrubbed of secrets, paths and project names. Nothing is posted unless you opt
in. [How it works](docs/self_improvement.md).

---

<div align="center">
<sub>
<a href="docs/README.md">Docs</a> ·
<a href="CHANGELOG.md">Changelog</a> ·
<a href="CONTRIBUTING.md">Contributing</a> ·
<a href="SECURITY.md">Security</a> ·
MIT licensed ·
<a href="#top">Back to top</a>
</sub>
</div>
