<a id="top"></a>

<div align="center">

# 🚢 shipkit

**Agent skills that build, break, document, and hand off software — and improve with every project.**

<br/>

[![CI](https://img.shields.io/github/actions/workflow/status/kshanxs/shipkit/test.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI&labelColor=1e293b)](https://github.com/kshanxs/shipkit/actions/workflows/test.yml)
![Python 3.11+ stdlib](https://img.shields.io/badge/Python-3.11%2B%20stdlib-2563eb?style=for-the-badge&logo=python&logoColor=white&labelColor=1e293b)
![Zero Dependencies](https://img.shields.io/badge/Dependencies-zero-059669?style=for-the-badge&labelColor=1e293b)
[![MIT License](https://img.shields.io/github/license/kshanxs/shipkit?style=for-the-badge&color=0ea5e9&labelColor=1e293b)](LICENSE)

[![Stars](https://img.shields.io/github/stars/kshanxs/shipkit?style=flat-square&logo=github&logoColor=white&color=334155&labelColor=0f172a)](https://github.com/kshanxs/shipkit/stargazers)
![Skills](https://img.shields.io/badge/skills-26%20%2B%204%20kits%20%2B%20autopilot-4f46e5?style=flat-square&labelColor=0f172a)
![Commands](https://img.shields.io/badge/slash%20commands-54-0284c7?style=flat-square&labelColor=0f172a)
[![Last Commit](https://img.shields.io/github/last-commit/kshanxs/shipkit?style=flat-square&logo=git&logoColor=white&color=334155&labelColor=0f172a)](https://github.com/kshanxs/shipkit/commits/main)
[![Issues](https://img.shields.io/github/issues/kshanxs/shipkit?style=flat-square&logo=github&logoColor=white&color=334155&labelColor=0f172a)](https://github.com/kshanxs/shipkit/issues)

<br/>

**[Quick Start](#-quick-start)** ·
**[Skills](#-skills)** ·
**[Self-Improvement](#-it-learns-from-real-projects)** ·
**[Docs](#-docs)** ·
**[Contributing](#-contributing)**

<sub>Works with <b>Claude Code</b> · <b>Cursor</b> · <b>Codex</b> · <b>Trae</b> · any stack</sub>

</div>

---

Coding agents are fast, and they forget. They skip the tenant check, ship without a test, leave the
changelog stale, and repeat last month's mistake.

**shipkit** fixes that with **26 focused skills**, **4 composable kits**, an **autopilot**, and
**25 dependency-free Python scripts** for the mechanical parts — all shaped by a single
`shipkit.toml` profile and a loop that turns lessons from real work back into better skills.

```mermaid
flowchart LR
    you(["You<br/>/shipkit or any request"]) --> router["Switchboard + Profile<br/>routes by request & shipkit.toml"]

    subgraph loop["The shipkit loop"]
        direction LR
        build["1. Build<br/>stack skills, wire, seed"] --> brk["2. Break & Test<br/>harden, sweep, load, ui"]
        brk --> docs["3. Docs & Flow<br/>changelog, map, loops, handoff"]
        docs --> learn["4. Learn<br/>scrubbed local lesson drafts"]
    end

    router --> build
    learn -. "opt-in PR / issue<br/>improves the skills" .-> router

    classDef entry fill:#0f172a,stroke:#334155,color:#f8fafc,stroke-width:2px
    classDef hub fill:#1e293b,stroke:#6366f1,color:#f8fafc,stroke-width:2px
    classDef build fill:#1d4ed8,stroke:#93c5fd,color:#ffffff
    classDef test fill:#b91c1c,stroke:#fca5a5,color:#ffffff
    classDef flow fill:#047857,stroke:#6ee7b7,color:#ffffff
    classDef learn fill:#6d28d9,stroke:#c4b5fd,color:#ffffff

    class you entry
    class router hub
    class build build
    class brk test
    class docs flow
    class learn learn
```

## ⚡ Quick start

**Into one project** (writes `.claude/`, `.agents/`, `.trae/`, and detects `shipkit.toml`):

```bash
git clone https://github.com/kshanxs/shipkit
./shipkit/install.sh path/to/your-project
```

**Once for every project** (symlinks into `~/.claude` and `~/.codex` so `git pull` updates all):

```bash
git clone https://github.com/kshanxs/shipkit
./shipkit/install.sh --global --hooks
python3 shipkit/skills/switchboard/scripts/doctor.py
```

Then ask your agent for `/profile` once to verify the detected project traits, and say
**"run shipkit"** (or `/shipkit`). The autopilot inspects your repository, runs what fits right
now, skips what does not apply, and tells you what is blocked and why.

> **Using Cursor, Codex, or Trae?** Replace `/command` with `@command` — or just describe what you
> need and let `switchboard` route it. See [Install docs](docs/install.md) for `--claude`, `--agents`,
> `--link`, `--skills`, and `--dry-run`.

## 🎯 The taste behind it

- **Test first, then break it.** Every flaw found gets a failing test before the fix.
- **Docs are part of the change.** Changelog, spec, and tracker move in the same commit.
- **Safe to run twice.** Check before changing, offer `--dry-run`, never delete by default.
- **No one's machine in the code.** No hardcoded user, host, path, or secret.
- **Verify before claiming.** "Done" requires output you have actually read.

## 🧰 Skills

### Build

| Skill | Command | What it does |
|---|---|---|
| [stack-backend](skills/stack-backend/) | `/api` | APIs: tenant isolation, transactions, migrations, query plans, tests |
| [stack-web](skills/stack-web/) | `/web` | Vite and Vite+ front ends: routing, server state, themes, accessibility |
| [stack-native](skills/stack-native/) | `/native` | React Native and Expo, with an offline-first database and sync |
| [stack-cli](skills/stack-cli/) | `/cli` | CLIs, scripts, services, and infrastructure: safe re-runs, dry runs, unattended runs |
| [stack-container](skills/stack-container/) | `/docker` | Dockerfiles and compose: small images, fast rebuilds, no baked secrets, non-root, clean stop |
| [wire-api](skills/wire-api/) | `/wire` | Connect a screen to an endpoint without drift |
| [seedbed](skills/seedbed/) | `/seed` | Idempotent seed data and scenarios for every feature |
| [fanout](skills/fanout/) | `/fanout` | Parallel agents in isolated worktrees, landed one at a time |

### Break & Test

| Skill | Command | What it does |
|---|---|---|
| [harden](skills/harden/) | `/harden` | Test first, then break it on purpose (matrix, isolation sweep, fuzzing) |
| [bug-sweep](skills/bug-sweep/) | `/sweep` | Hunt for leaks, races, and permission gaps; verify every finding |
| [load-sim](skills/load-sim/) | `/load` | Simulate realistic multi-tenant traffic and felt latency |
| [perf-watch](skills/perf-watch/) | `/perf` | Latency, slow queries, plans, and resources during a run |
| [ui-sweep](skills/ui-sweep/) | `/ui` | Find and fix layout, responsive, accessibility, and interaction bugs |
| [triage-report](skills/triage-report/) | `/triage` | One severity-ranked report backed by evidence |
| [ship-check](skills/ship-check/) | `/ship` | Read-only launch-readiness audit filtered by project profile |

### Agents

Opt-in workflows for isolation, ambitious targets, and multi-agent verification. Never started automatically by the autopilot.

| Skill | Command | What it does |
|---|---|---|
| [agent-sandbox](skills/agent-sandbox/) | `/sbx` | Run agents in Docker Sandboxes (microVMs) with locked-down files, keys, and network |
| [crucible](skills/crucible/) | `/crucible` | Multi-agent build and verify: evals first, separate verifier and judge, retries, lessons as rules |
| [moonshot](skills/moonshot/) | `/moonshot` | Ambitious runs toward a numeric target, distilled into small pull requests |

### Docs & Flow

| Skill | Command | What it does |
|---|---|---|
| [docsync](skills/docsync/) | `/docs` | The documentation contract, enforced by `check_docs.py` and hooks |
| [feature-map](skills/feature-map/) | `/fmap` | What is built, organized by feature and tier |
| [open-loops](skills/open-loops/) | `/loops` | Open questions, anchored directly to the code |
| [handoff](skills/handoff/) | `/handoff` | Persistent memory between agent sessions |
| [ketchup](skills/ketchup/) | `/ketchup` | Catch up on a thread or branch: what changed, whether it is needed, your calls |
| [shipkit-feedback](skills/shipkit-feedback/) | `/skillfix` | Turn a real lesson into a scrubbed, generic shipkit issue or PR |
| [switchboard](skills/switchboard/) | `/sb` | Routes requests to the right skills by command, phrase, or file path |
| [profile](skills/profile/) | `/profile` | Detects what the project is and writes `shipkit.toml` |

### Kits

One command runs a whole group in order, skipping what does not apply and flagging anything blocked. [How kits decide →](docs/kits.md)

| Kit | Command | What it runs |
|---|---|---|
| [kit-build](skills/kit-build/) | `/build` | Only the stack skills the work touches, gated by each stack's tests |
| [kit-break](skills/kit-break/) | `/break` | `quick`: harden, sweep, UI sweep, triage · `full`: adds load & perf · `launch`: adds audit |
| [kit-flow](skills/kit-flow/) | `/flow` | Close the session (docs, map, loops, handoff); `/flow start` opens the next one |
| [kit-feature](skills/kit-feature/) | `/feature` | Full cycle: build → break → flow |
| [autopilot](skills/autopilot/) | `/shipkit` | Say "run shipkit" — it reads the repo and picks the rest |

## 🧠 It learns from real projects

At the end of a `/flow` or `/feature` session, the agent checks whether a skill misled it or
taught it something new and drafts a general lesson locally. Every draft is scrubbed of secrets,
emails, paths, and project names — and **nothing is posted unless you opt in**.
[How self-improvement works →](docs/self_improvement.md)

## 📖 Docs

| Guide | What you'll find |
|---|---|
| [Docs index](docs/README.md) | Overview and recommended reading order |
| [Install](docs/install.md) | Per-project, global, manual setup, options, and `doctor.py` |
| [Configuration](docs/configuration.md) | `shipkit.toml`, the `[project]` profile, and per-skill files |
| [Kits & the autopilot](docs/kits.md) | How steps are planned, skipped, blocked, and run |
| [How the skills work](docs/how_it_works.md) | Architecture, hand-offs, and switchboard routing diagrams |
| [Slash commands](docs/commands.md) | All 54 commands and aliases by group |
| [Self-improvement](docs/self_improvement.md) | Feedback loop, privacy rules, and untrusted-content protection |
| [Development](docs/development.md) | Running tests, layout checks, and contributing rules |

## 🤝 Contributing

Lessons from real projects are the most valuable contributions.
[Open an issue](https://github.com/kshanxs/shipkit/issues/new/choose), read
[CONTRIBUTING.md](CONTRIBUTING.md), or report security vulnerabilities privately via
[SECURITY.md](SECURITY.md).

---

<div align="center">

[![GitHub](https://img.shields.io/badge/kshanxs%2Fshipkit-0f172a?style=flat-square&logo=github&logoColor=white)](https://github.com/kshanxs/shipkit)
[![Changelog](https://img.shields.io/badge/changelog-Keep%20a%20Changelog-1e293b?style=flat-square)](CHANGELOG.md)
[![Contributing](https://img.shields.io/badge/PRs-welcome-059669?style=flat-square)](CONTRIBUTING.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-0ea5e9?style=flat-square)](LICENSE)

<sub>
<a href="docs/README.md">Docs</a> ·
<a href="CHANGELOG.md">Changelog</a> ·
<a href="CONTRIBUTING.md">Contributing</a> ·
<a href="SECURITY.md">Security</a> ·
<a href="https://github.com/kshanxs/shipkit/issues">Issues</a> ·
<a href="#top">Back to top ↑</a>
</sub>

</div>
