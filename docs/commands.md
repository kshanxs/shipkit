# Slash commands

shipkit ships **54 slash commands** across **31 skills and kits** (primary commands plus short
aliases).

Every command follows `/<short> <what to do>`, for example:

```text
/harden the checkout endpoint against double submit
/break full
/flow start
/ketchup
```

In Cursor, Codex, or Trae (or any agent without slash commands), write `@<short>` in your message
instead, or describe the task in plain words and let `switchboard` route it.

## Build

| Primary | Aliases | Skill | What it does |
|---|---|---|---|
| `/api` | `/be` | [stack-backend](../skills/stack-backend/) | Backend APIs, isolation, transactions, migrations |
| `/web` | `/fe` | [stack-web](../skills/stack-web/) | Vite and Vite+ front ends |
| `/native` | `/rn`, `/mobile` | [stack-native](../skills/stack-native/) | React Native and Expo with offline sync |
| `/cli` | `/shell` | [stack-cli](../skills/stack-cli/) | CLIs, scripts, services, and infrastructure |
| `/docker` | `/container` | [stack-container](../skills/stack-container/) | Dockerfiles, `.dockerignore`, and compose |
| `/wire` | — | [wire-api](../skills/wire-api/) | Wire a screen to an endpoint |
| `/seed` | — | [seedbed](../skills/seedbed/) | Idempotent seed data and scenarios |
| `/fanout` | `/par` | [fanout](../skills/fanout/) | Parallel agents in isolated worktrees |

## Break & Test

| Primary | Aliases | Skill | What it does |
|---|---|---|---|
| `/harden` | `/bth` | [harden](../skills/harden/) | Test first, then break it on purpose |
| `/sweep` | `/hunt` | [bug-sweep](../skills/bug-sweep/) | Hunt for leaks, races, and permission gaps |
| `/load` | `/sim` | [load-sim](../skills/load-sim/) | Multi-tenant load simulation and felt latency |
| `/perf` | `/mon` | [perf-watch](../skills/perf-watch/) | Latency, query plans, and resource monitoring |
| `/ui` | — | [ui-sweep](../skills/ui-sweep/) | Layout, responsive, accessibility, and UX bugs |
| `/triage` | `/report` | [triage-report](../skills/triage-report/) | Severity-ranked report with evidence |
| `/ship` | `/ready` | [ship-check](../skills/ship-check/) | Read-only launch-readiness audit |

## Agents (opt-in)

Never started automatically by the autopilot or kits.

| Primary | Aliases | Skill | What it does |
|---|---|---|---|
| `/sbx` | `/isolate` | [agent-sandbox](../skills/agent-sandbox/) | Run agents in Docker Sandboxes (microVMs) |
| `/crucible` | — | [crucible](../skills/crucible/) | Multi-agent build and verify with evals and judge |
| `/moonshot` | `/distill` | [moonshot](../skills/moonshot/) | Ambitious numeric-target runs distilled into PRs |

## Docs & Flow

| Primary | Aliases | Skill | What it does |
|---|---|---|---|
| `/docs` | `/ds` | [docsync](../skills/docsync/) | Documentation contract, checker, and hooks |
| `/fmap` | `/features` | [feature-map](../skills/feature-map/) | Feature catalog and tier counts |
| `/loops` | `/oq` | [open-loops](../skills/open-loops/) | Open questions anchored to code |
| `/handoff` | — | [handoff](../skills/handoff/) | Session-to-session memory file |
| `/ketchup` | `/catchup` | [ketchup](../skills/ketchup/) | Catch up on a thread or branch before acting |
| `/skillfix` | — | [shipkit-feedback](../skills/shipkit-feedback/) | Turn a lesson into a scrubbed issue or PR |
| `/sb` | `/route` | [switchboard](../skills/switchboard/) | Route requests to skills |
| `/profile` | `/configure` | [profile](../skills/profile/) | Detect project traits and write `shipkit.toml` |

## Kits & Autopilot

| Primary | Aliases | Skill | What it does |
|---|---|---|---|
| `/build` | — | [kit-build](../skills/kit-build/) | Run the stack skills the change touches |
| `/break` | `/bt` | [kit-break](../skills/kit-break/) | `quick`, `full`, or `launch` verification suite |
| `/flow` | — | [kit-flow](../skills/kit-flow/) | Close the session (`/flow start` opens the next) |
| `/feature` | — | [kit-feature](../skills/kit-feature/) | Run build, break, and flow end to end |
| `/shipkit` | `/auto` | [autopilot](../skills/autopilot/) | Read the repo and run what fits right now |

The short names and trigger phrases live in [skills/switchboard/skills.toml](../skills/switchboard/skills.toml).
After editing it, regenerate the command files with:

```bash
python3 skills/switchboard/scripts/route.py --write
```
