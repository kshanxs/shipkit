# Kits and the autopilot

A kit runs a group of skills in order. It plans every step first, and each step gets one state:

- `run`: the step applies and runs now.
- `skip`: the step does not apply. The plan prints why.
- `blocked`: the step applies but cannot run yet. The plan prints what it needs.

## The kits

```mermaid
flowchart LR
    feature(["/feature"]) --> build["/build"] --> brk["/break"] --> flow["/flow"]

    classDef b fill:#1d4ed8,color:#fff,stroke:#1d4ed8
    classDef t fill:#b91c1c,color:#fff,stroke:#b91c1c
    classDef f fill:#047857,color:#fff,stroke:#047857
    class build b
    class brk t
    class flow f
```

| Kit | Command | Steps |
|---|---|---|
| `kit-build` | `/build` | `handoff` and `open-loops`, then `fanout` for parallel work, then each stack skill the work touches. `wire-api` runs when an API and a screen both change, and `seedbed` when the data model changes. A stack's failing tests stop the kit. |
| `kit-break` | `/break` | `quick` (default): `harden`, `bug-sweep`, `suit-up` when web files changed, and `triage-report`. `full` adds `load-sim` and `perf-watch`. `launch` adds `ship-check`. |
| `kit-flow` | `/flow` | `docsync`, `feature-map`, `open-loops`, then a `handoff` row. `/flow start` reads the handoff and the open questions instead. |
| `kit-feature` | `/feature` | `/build`, then `/break` at `quick`, then `/flow`. |

A step whose traits are missing from the [project profile](configuration.md) is skipped. Each
step's traits are its `needs` in [kits.toml](../skills/switchboard/kits.toml).

Kits and the autopilot never start `agent-sandbox`, `crucible`, `moonshot`, `ketchup` or
`clean-slate`. Call those by name. `t3-cerebro` is not a step either: `fanout` uses it to pick each agent's model in T3 Code.

## The autopilot

Say **"run shipkit"** or `/shipkit`. The autopilot reads the request and the repository: changes,
commits, schema, registers and whether the local stack answers. The first rule that matches picks
what runs:

| The request or repository shows | Runs |
|---|---|
| A skill or kit by name | That one |
| A launch | `/break launch` |
| The start or end of a session | `/flow start` or `/flow` |
| A new feature | `/feature` |
| Code changed and not yet proven | `/break`, `/seed` if the schema changed, then `/flow` |
| Only docs changed | `/flow` |
| Nothing changed | `/flow start` |

`/break full` is offered only when `load-scenario.toml` points at this machine and the local stack
answers. Nothing runs against production.

## Plan without running

```bash
python3 skills/switchboard/scripts/kit.py auto                     # what fits now
python3 skills/switchboard/scripts/kit.py plan break --tier full   # one kit's plan
```

```text
kit: break (full)

 1. run       harden         test first, then break the changed areas; every flaw a failing test, then the fix
                             └ 4 changed code files against origin/main
 2. run       bug-sweep      review the new commits (full: and sweep one area); verify before reporting
                             └ 2 new commits on this branch
 3. blocked   load-sim       many tenants' real usage on the local stack; thresholds pass or fail
                             └ nothing answers at http://localhost:8000: start the local stack on a scratch database
 4. blocked   perf-watch     collect latency, slow queries, pool, CPU and memory while load-sim runs
                             └ nothing answers at http://localhost:8000: start the local stack on a scratch database
 5. run       triage-report  one severity-ranked report of everything above
                             └ one report from harden, bug-sweep
```
