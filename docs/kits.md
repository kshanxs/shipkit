# Kits and the autopilot

A kit runs a group's skills **in order**, executing only the steps that fit the repository
**right now**. Every step resolves to one of three states:

| State | Meaning |
|---|---|
| `run` | The step applies and runs now |
| `skip` | The step does not apply, with the reason printed |
| `blocked` | The step applies but cannot run yet, with what is needed to unblock it |

| Kit | Command | What it runs |
|---|---|---|
| `kit-build` | `/build` | `handoff` and `open-loops`, `fanout` when work is parallel, then only the stack skills the work touches (`stack-backend`, `stack-web`, `stack-native`, `stack-cli`, `stack-container`), `wire-api` when API and screen both change, `seedbed` when the data model changes; each stack's tests gate the next step |
| `kit-break` | `/break` | **quick** (default): `harden` on changed areas, `bug-sweep` on new commits, `ui-sweep` when web files changed, and `triage-report`. **full**: adds `load-sim` and `perf-watch` on the local stack. **launch**: adds `ship-check` |
| `kit-flow` | `/flow` | End of session: `docsync`, `feature-map`, `open-loops`, and a `handoff` row. `/flow start` reads the handoff and open questions |
| `kit-feature` | `/feature` | Full cycle: `build`, then `break` (quick), then `flow` |

Opt-in skills (`crucible`, `agent-sandbox`, `moonshot`) and `ketchup` are never started by the
kits or the autopilot — invoke them directly by command or name.

## The autopilot

Say **"run shipkit"** (or `/shipkit`) and nothing else. The autopilot inspects the repository,
picks the kits and skills that fit right now, runs them, and reports what is blocked and why.

```mermaid
flowchart LR
    you(["run shipkit"]) --> auto["autopilot<br/>kit.py auto"]
    auto --> state[("repository state<br/>changes, commits, schema,<br/>registers, local stack")]
    state --> auto
    auto --> now["Now"]
    auto --> ready["Ready when you want"]
    auto --> notnow["Not now, and why"]
    now --> kits
    subgraph kits["Kits: each plans its own steps"]
        direction TB
        build["/build"]
        brk["/break"]
        flow["/flow"]
        feat["/feature = build, break, flow"]
    end
```

Decision order (first matching rule wins):

| What the repository or request shows | Runs now |
|---|---|
| A specific skill or kit is named | That one |
| Preparing to launch | `/break launch` |
| Starting or ending a session | `/flow start`, or `/flow` |
| New feature request ("add invoices with a list screen") | `/feature` |
| Code changed and is not yet proven | `/break`, `/seed` if the schema changed, then `/flow` |
| Only docs changed | `/flow` |
| Nothing changed | `/flow start` |

`/break full` is offered only when `load-scenario.toml` points at this machine and the local stack
responds. Nothing runs against production.

## Planning without running

```bash
python3 skills/switchboard/scripts/kit.py auto                     # what fits now
python3 skills/switchboard/scripts/kit.py plan break --tier full   # dry-run one kit's plan
```

Example output:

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

Steps whose required traits are absent from the project profile are skipped with the reason, driven
by `needs` in [skills/switchboard/kits.toml](../skills/switchboard/kits.toml). See
[Configuration](configuration.md).
