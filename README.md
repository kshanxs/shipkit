<a id="top"></a>

<div align="center">

# 🚢 shipkit

**Agent skills that build, break, document and hand off software, and get better with every project.**

[![CI](https://img.shields.io/github/actions/workflow/status/kshanxs/shipkit/test.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI&labelColor=1e293b)](https://github.com/kshanxs/shipkit/actions/workflows/test.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B%20stdlib-2563eb?style=for-the-badge&logo=python&logoColor=white&labelColor=1e293b)
[![MIT License](https://img.shields.io/github/license/kshanxs/shipkit?style=for-the-badge&color=0ea5e9&labelColor=1e293b)](LICENSE)

[Quick start](#quick-start) · [Skills](#skills) · [Docs](docs/README.md) · [Contributing](CONTRIBUTING.md)

<sub>Claude Code · Cursor · Codex · Trae</sub>

</div>

Coding agents are fast, and they forget. They skip the tenant check, ship without a test and leave
the changelog stale. shipkit gives them 26 skills, 4 kits and an autopilot that hold them to the
same rules every time. One `shipkit.toml` profile decides which rules apply to your project.

```mermaid
flowchart LR
    you(["You: /shipkit"]) --> build["Build"]
    build --> brk["Break & Test"]
    brk --> docs["Docs & Flow"]
    docs --> learn["Learn"]
    learn -. "opt-in issue or PR" .-> skills[("Better skills")]
    skills -.-> build

    classDef b fill:#1d4ed8,stroke:#93c5fd,color:#fff
    classDef t fill:#b91c1c,stroke:#fca5a5,color:#fff
    classDef f fill:#047857,stroke:#6ee7b7,color:#fff
    classDef l fill:#6d28d9,stroke:#c4b5fd,color:#fff
    class build b
    class brk t
    class docs f
    class learn,skills l
```

## Quick start

```bash
git clone https://github.com/kshanxs/shipkit
./shipkit/install.sh path/to/your-project   # into one project
./shipkit/install.sh --global --hooks       # or once, for every project
```

Then tell your agent **"run shipkit"**. The autopilot reads the repository, runs the skills that fit
now and says what it skipped and why. Run `/profile` once to check what it detected about your
project. In Cursor, Codex or Trae, write `@command` instead of `/command`.
[All install options](docs/install.md).

## Skills

### Build

| Skill | Command | What it does |
|---|---|---|
| [stack-backend](skills/stack-backend/) | `/api` | APIs: tenant isolation, transactions, migrations, tests |
| [stack-web](skills/stack-web/) | `/web` | Vite front ends: routing, server state, accessibility |
| [stack-native](skills/stack-native/) | `/native` | React Native and Expo with offline sync |
| [stack-cli](skills/stack-cli/) | `/cli` | CLIs, scripts and services that are safe to re-run |
| [stack-container](skills/stack-container/) | `/docker` | Small, non-root images with no baked secrets |
| [wire-api](skills/wire-api/) | `/wire` | Connect a screen to an endpoint without drift |
| [seedbed](skills/seedbed/) | `/seed` | Idempotent seed data for every feature |
| [fanout](skills/fanout/) | `/fanout` | Parallel agents in their own worktrees |

### Break & Test

| Skill | Command | What it does |
|---|---|---|
| [harden](skills/harden/) | `/harden` | Write the test first, then try to break the code |
| [bug-sweep](skills/bug-sweep/) | `/sweep` | Hunt leaks, races and permission gaps |
| [load-sim](skills/load-sim/) | `/load` | Simulate many tenants of real traffic |
| [perf-watch](skills/perf-watch/) | `/perf` | Latency, slow queries and resources during a run |
| [ui-sweep](skills/ui-sweep/) | `/ui` | Layout, responsive and accessibility bugs |
| [triage-report](skills/triage-report/) | `/triage` | One ranked report with evidence |
| [ship-check](skills/ship-check/) | `/ship` | Read-only launch-readiness audit |

### Docs & Flow

| Skill | Command | What it does |
|---|---|---|
| [docsync](skills/docsync/) | `/docs` | Changelogs, specs and registers, checked by a script |
| [feature-map](skills/feature-map/) | `/fmap` | What is built, by feature and tier |
| [open-loops](skills/open-loops/) | `/loops` | Open questions, anchored to the code |
| [handoff](skills/handoff/) | `/handoff` | Memory between agent sessions |
| [ketchup](skills/ketchup/) | `/ketchup` | Catch up on a thread or branch |
| [shipkit-feedback](skills/shipkit-feedback/) | `/skillfix` | Turn a lesson into a shipkit issue or PR |
| [switchboard](skills/switchboard/) | `/sb` | Route a request to the right skills |
| [profile](skills/profile/) | `/profile` | Detect the project and write `shipkit.toml` |

### Agents

Opt-in only. The autopilot never starts these.

| Skill | Command | What it does |
|---|---|---|
| [agent-sandbox](skills/agent-sandbox/) | `/sbx` | Run agents in Docker Sandbox microVMs |
| [crucible](skills/crucible/) | `/crucible` | Multi-agent build with a separate verifier and judge |
| [moonshot](skills/moonshot/) | `/moonshot` | Long runs toward a numeric target |

### Kits

A kit runs a group in order and skips what does not apply. [How kits decide](docs/kits.md).

| Kit | Command | What it runs |
|---|---|---|
| [kit-build](skills/kit-build/) | `/build` | The stack skills the work touches |
| [kit-break](skills/kit-break/) | `/break` | `quick`, `full` or `launch` test tiers |
| [kit-flow](skills/kit-flow/) | `/flow` | Close the session, or open one with `/flow start` |
| [kit-feature](skills/kit-feature/) | `/feature` | Build, then break, then flow |
| [autopilot](skills/autopilot/) | `/shipkit` | Reads the repo and picks the rest |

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
