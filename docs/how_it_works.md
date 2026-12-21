# How the skills work

Each skill is a self-contained folder under `skills/` with a `SKILL.md` (the instructions the agent
follows), a short `README.md`, and — where useful — standard-library Python scripts, references,
and tests.

| File or folder | Role |
|---|---|
| `SKILL.md` | Literal workflow the agent reads first: prerequisites, steps, checks, and done criteria |
| `README.md` | Human summary: group, commands, when to use it, and a quick example |
| `scripts/` | Dependency-free Python 3.11+ helpers that read `shipkit.toml` and skip missing files |
| `references/` | Deeper playbooks, config schemas, and stack-specific templates loaded on demand |
| `tests/` | Unit tests run by `uv run pytest` (omitted when copied into a target project) |

How the pieces fit together at runtime:

- **Agents load `SKILL.md`.** Claude Code reads `.claude/skills/` (by description or slash
  command); Cursor and Codex read `.agents/skills/` through `AGENTS.md`; Trae reads
  `.trae/skills/`.
- **Scripts handle mechanical checks.** Plain Python 3.11+ stdlib only, so they run with `python3`
  or `uv run python` in any project with no extra installs.
- **Skills hand work to each other.** Stack skills end in `docsync`; `harden`'s attack log lives in
  `docsync` and its matrix feeds `bug-sweep`, `load-sim`, and `triage-report`; `fanout` reserves
  numbers from `open-loops` and `docsync` and lands through `docsync`'s checks; `crucible` builds
  on `fanout` with an eval-first verifier and judge gate.
- **The switchboard routes.** `/cmd` or `@cmd` invokes a skill directly; otherwise trigger phrases
  and changed file paths in `skills/switchboard/skills.toml` select up to four skills.

## All groups and kits

```mermaid
flowchart LR
    subgraph build["Build"]
        direction TB
        be["stack-backend"]
        web["stack-web"]
        rn["stack-native"]
        cli["stack-cli"]
        ctr["stack-container"]
        wire["wire-api"]
        seed["seedbed"]
        fan["fanout"]
    end
    subgraph test["Break & Test"]
        direction TB
        harden["harden"]
        sweep["bug-sweep"]
        load["load-sim"]
        perf["perf-watch"]
        ui["ui-sweep"]
        triage["triage-report"]
        ship["ship-check"]
    end
    subgraph flow["Docs & Flow"]
        direction TB
        docs["docsync"]
        fmap["feature-map"]
        loops["open-loops"]
        hand["handoff"]
        ketch["ketchup"]
        feedback["shipkit-feedback"]
        sb["switchboard"]
        prof["profile"]
    end
    subgraph agents["Agents (opt-in)"]
        direction TB
        sbx["agent-sandbox"]
        cruc["crucible"]
        moon["moonshot"]
    end
    subgraph kits["Kits & Autopilot"]
        direction TB
        kb["kit-build"]
        kk["kit-break"]
        kf["kit-flow"]
        kfeat["kit-feature"]
        auto["autopilot"]
    end

    build --> test --> flow
    flow -. "next session" .-> build
    kits -. "orchestrate" .-> build
    kits -. "orchestrate" .-> test
    kits -. "orchestrate" .-> flow
    agents -. "opt-in only" .-> build
```

## A feature, end to end

```mermaid
flowchart TB
    subgraph plan["1. Start and build"]
        direction LR
        start(["a feature"]) --> handoffr["handoff<br/>read where we left off"]
        handoffr --> loops1["open-loops<br/>check open questions"]
        loops1 --> buildc{"one agent<br/>or several?"}
        buildc -- one --> stack["stack-backend, stack-web,<br/>stack-native, stack-cli,<br/>stack-container"]
        buildc -- several --> fanout["fanout<br/>worktrees, owned paths"]
        fanout --> stack
    end
    subgraph prove["2. Prove and record"]
        direction LR
        wire["wire-api<br/>screen to endpoint"] --> seed["seedbed<br/>demo and test data"]
        seed --> harden["harden<br/>test first, then break it"]
        harden --> ui["ui-sweep<br/>(when web changed)"]
        ui --> docs["docsync<br/>changelog, spec, tracker"]
        docs --> fmap["feature-map<br/>what is built"]
        fmap --> handoffw(["handoff<br/>log the session"])
    end
    plan --> prove
```

## How the skills hand off

```mermaid
flowchart LR
    be["stack-backend"] --> docs["docsync"]
    web["stack-web"] --> docs
    rn["stack-native"] --> docs
    cli["stack-cli"] --> docs
    ctr["stack-container"] --> docs
    wire["wire-api"] -- "tracker status" --> docs
    harden["harden"] -- "attack log" --> docs
    harden -- "test matrix" --> sweep["bug-sweep"]
    harden -- "test matrix" --> load["load-sim"]
    harden -- "matrix coverage" --> triage["triage-report"]
    ui["ui-sweep"] --> triage
    load --> perf["perf-watch"]
    perf -- "stats.md" --> triage
    sweep --> triage
    fan["fanout"] -- "reserves numbers" --> loops["open-loops"]
    fan -- "reserves numbers,<br/>lands with checks" --> docs
    cruc["crucible"] -- "parallel build & land" --> fan
    ketch["ketchup"] -. "reads" .-> hand["handoff"]
    docs <--> fmap["feature-map"]
    ship["ship-check"] -. "reads" .-> docs
    sbx["agent-sandbox"] -. "isolates runs" .-> fan
    moon["moonshot"] -. "distills PRs" .-> docs
```

## How the switchboard routes a message

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant Hook as switchboard hook<br/>(UserPromptSubmit)
    participant Route as route.py + skills.toml
    participant Prof as project.py + shipkit.toml
    participant Agent
    You->>Hook: "/harden the checkout endpoint against double submit"
    Hook->>Route: names, slash commands, trigger phrases, file paths
    Route-->>Hook: up to four skills: harden, stack-backend, docsync
    Hook->>Prof: read active project traits
    Prof-->>Hook: e.g. saas, multi-tenant, payments
    Hook-->>Agent: suggested skills + applicable traits
    Agent->>Agent: load each SKILL.md and follow it literally
    Agent-->>You: failing tests, fix, verified output, updated docs
```
