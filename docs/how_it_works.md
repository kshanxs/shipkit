# How the skills work

Each skill is a folder under `skills/`:

| Path | What it holds |
|---|---|
| `SKILL.md` | The steps the agent follows, with its checks and what counts as done |
| `README.md` | A short summary for people |
| `scripts/` | Python 3.11 helpers, standard library only, that read `shipkit.toml` |
| `references/` | Longer guides the agent loads when a step needs them |
| `tests/` | The skill's tests. The installer leaves them out. |

Claude Code loads skills from `.claude/skills/`, Cursor and Codex from `.agents/skills/` through
`AGENTS.md`, and Trae from `.trae/skills/`. The scripts need no installs, so `python3` runs them in
any project.

## How the skills hand off

Every stack skill ends in `docsync`. `harden` writes the test matrix that the sweep, the load run and
the report read.

```mermaid
flowchart LR
    stacks["stack skills"] --> docs["docsync"]
    wire["wire-api"] -- "tracker status" --> docs
    harden["harden"] -- "attack log" --> docs
    harden -- "test matrix" --> sweep["bug-sweep"]
    harden -- "test matrix" --> load["load-sim"]
    load --> perf["perf-watch"]
    sweep --> triage["triage-report"]
    perf -- "stats.md" --> triage
    ui["ui-sweep"] --> triage
    fan["fanout"] -- "reserves numbers" --> loops["open-loops"]
    fan -- "lands with checks" --> docs
    cruc["crucible"] --> fan
    docs <--> fmap["feature-map"]
    ketch["ketchup"] -. "reads" .-> hand["handoff"]
```

## How the switchboard routes a message

A `/command` or `@command` calls one skill. Any other message is matched against the trigger phrases
and file paths in [skills.toml](../skills/switchboard/skills.toml), which suggest up to four skills.

```mermaid
sequenceDiagram
    actor You
    participant Hook as switchboard hook
    participant Route as route.py
    participant Prof as project.py
    participant Agent
    You->>Hook: "/harden the checkout endpoint"
    Hook->>Route: commands, phrases, changed paths
    Route-->>Hook: harden, stack-backend, docsync
    Hook->>Prof: read shipkit.toml
    Prof-->>Hook: saas, multi-tenant, payments
    Hook-->>Agent: skills to load and traits that apply
    Agent-->>You: failing test, fix, output, docs
```
