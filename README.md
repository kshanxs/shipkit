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

> Shipkit is mostly run on **T3 Code**, and we recommend using T3 Code for the full workflow.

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

These are the ones to start with. The kits run the other skills for you.
[All 28 skills, 4 kits and the autopilot](docs/skills.md).

### Kits

| Kit | Command | What it runs |
|---|---|---|
| [autopilot](skills/autopilot/) | `/shipkit` | Say "run shipkit". It reads the repo, runs what fits now and says what it skipped and why. |
| [kit-feature](skills/kit-feature/) | `/feature` | A feature from request to recorded: `/build`, then `/break`, then `/flow` |
| [kit-build](skills/kit-build/) | `/build` | `handoff` and `open-loops`, then only the stack skills the work touches. A stack's failing tests stop the kit. |
| [kit-break](skills/kit-break/) | `/break` | `quick`: harden, sweep, Suit Up, triage. `full` adds load and perf stats. `launch` adds the launch audit. |
| [kit-flow](skills/kit-flow/) | `/flow` | Close a session with docs, feature map, open questions and a handoff row. `/flow start` opens the next. |

### Main skills

| Skill | Command | What it does |
|---|---|---|
| [profile](skills/profile/) | `/profile` | Detect what the project is (SaaS, CLI, library and more) and write `shipkit.toml`, so skills run only what fits |
| [harden](skills/harden/) | `/harden` | Write the test first, then attack the code with hostile input, other tenants, races and replays. Every flaw becomes a failing test. |
| [suit-up](skills/suit-up/) | `/suit`, `/ui` | Suit Up: measure every page of a web front end at desktop and phone widths, then fix its layout, responsive, accessibility and interaction bugs |
| [ship-check](skills/ship-check/) | `/ship` | Read-only launch audit against a checklist. An item counts as done only with a real file path. |
| [docsync](skills/docsync/) | `/docs` | The docs contract: changelog, spec and tracker change with the code, enforced by `check_docs.py` and git hooks |
| [ketchup](skills/ketchup/) | `/ketchup` | Catch up on a thread or branch: what changed, whether the work is still needed, and every call waiting on you |
| [clean-slate](skills/clean-slate/) | `/clean` | Clean Slate: free disk space without losing work. It finds what fills the disk, proves each folder is saved elsewhere and unused, and clears what you agree to, on any of your machines |
| [fanout](skills/fanout/) | `/fanout` | Run several agents at once, each in its own worktree, and land their branches one at a time |
| [t3-cerebro](skills/t3-cerebro/) | `/cerebro` | Pick the provider, model and effort for each T3 Code subagent from quota, researched scores and your own results |
| [crucible](skills/crucible/) | `/crucible` | Multi-agent build: evals first, parallel builders, a separate verifier and judge, three retries, each lesson kept as a rule |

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
