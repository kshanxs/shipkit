# How the skills work

Each skill is a folder under `skills/`:

| Path | What it holds |
|---|---|
| `SKILL.md` | The steps the agent follows, with its checks and what counts as done |
| `README.md` | A short summary for people |
| `scripts/` | Python 3.11 helpers, standard library only, that read `shipkit.toml` |
| `references/` | Longer guides the agent loads when a step needs them |
| `tests/` | The skill's tests. The installer leaves them out. |

Claude Code loads skills from `.claude/skills/`. Codex, Antigravity, Grok Build and Muse Code load them
from `.agents/skills/`. The scripts need no installs, so `python3` runs them in any project.

## How the skills hand off

Every stack skill ends in `docsync`. `harden` writes the test matrix that the sweep, the load run and
the report read. In T3 Code, `fanout` asks `t3-cerebro` which model each agent runs on.

```mermaid
flowchart LR
    stacks[stack skills] --> docsync
    cerebro[t3-cerebro] --> fanout --> docsync
    harden --> docsync
    harden --> sweep[bug-sweep] --> triage[triage-report]
    harden --> load[load-sim] --> perf[perf-watch] --> triage
    suit[suit-up] --> triage
    docsync <--> fmap[feature-map]

    classDef b fill:#1d4ed8,color:#fff,stroke:#1d4ed8
    classDef t fill:#b91c1c,color:#fff,stroke:#b91c1c
    classDef f fill:#047857,color:#fff,stroke:#047857
    classDef a fill:#6d28d9,color:#fff,stroke:#6d28d9
    class stacks b
    class harden,sweep,load,perf,triage,suit t
    class docsync,fmap f
    class cerebro,fanout a
```

## How the switchboard routes a message

A `/command` or `@command` calls one skill. Any other message is matched against the trigger phrases
and file paths in [skills.toml](../skills/switchboard/skills.toml), which suggest up to four skills.
The hook also reads the project traits from `shipkit.toml` and passes them to the agent with
the suggested skills.
