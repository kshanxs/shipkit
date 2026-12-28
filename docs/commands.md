# Slash commands

Write `/<command> <what to do>`. In Codex, Antigravity, Grok Build or Muse Code, write `@<command>`, or describe the task
and let `switchboard` route it.

```text
/harden the checkout endpoint against double submit
/break full
/flow start
```

| Group | Command | Aliases | Skill |
|---|---|---|---|
| Build | `/api` | `/be` | [stack-backend](../skills/stack-backend/) |
| | `/web` | `/fe` | [stack-web](../skills/stack-web/) |
| | `/native` | `/rn`, `/mobile` | [stack-native](../skills/stack-native/) |
| | `/cli` | `/shell` | [stack-cli](../skills/stack-cli/) |
| | `/docker` | `/container` | [stack-container](../skills/stack-container/) |
| | `/wire` | | [wire-api](../skills/wire-api/) |
| | `/seed` | | [seedbed](../skills/seedbed/) |
| Break & Test | `/harden` | `/bth` | [harden](../skills/harden/) |
| | `/sweep` | `/hunt` | [bug-sweep](../skills/bug-sweep/) |
| | `/load` | `/sim` | [load-sim](../skills/load-sim/) |
| | `/perf` | `/mon` | [perf-watch](../skills/perf-watch/) |
| | `/suit` | `/ui` | [suit-up](../skills/suit-up/) |
| | `/triage` | `/report` | [triage-report](../skills/triage-report/) |
| | `/ship` | `/ready` | [ship-check](../skills/ship-check/) |
| Docs & Flow | `/docs` | `/ds` | [docsync](../skills/docsync/) |
| | `/fmap` | `/features` | [feature-map](../skills/feature-map/) |
| | `/loops` | `/oq` | [open-loops](../skills/open-loops/) |
| | `/handoff` | | [handoff](../skills/handoff/) |
| | `/ketchup` | `/catchup` | [ketchup](../skills/ketchup/) |
| | `/clean` | | [clean-slate](../skills/clean-slate/) |
| | `/skillfix` | | [shipkit-feedback](../skills/shipkit-feedback/) |
| | `/sb` | `/route` | [switchboard](../skills/switchboard/) |
| | `/profile` | `/configure` | [profile](../skills/profile/) |
| Agents | `/fanout` | `/par` | [fanout](../skills/fanout/) |
| | `/cerebro` | | [t3-cerebro](../skills/t3-cerebro/) |
| | `/sbx` | `/isolate` | [agent-sandbox](../skills/agent-sandbox/) |
| | `/crucible` | | [crucible](../skills/crucible/) |
| | `/moonshot` | `/distill` | [moonshot](../skills/moonshot/) |
| Kits | `/build` | | [kit-build](../skills/kit-build/) |
| | `/break` | `/bt` | [kit-break](../skills/kit-break/) |
| | `/flow` | | [kit-flow](../skills/kit-flow/) |
| | `/feature` | | [kit-feature](../skills/kit-feature/) |
| | `/shipkit` | `/auto` | [autopilot](../skills/autopilot/) |

The commands and their trigger phrases come from
[skills.toml](../skills/switchboard/skills.toml). After you edit it, regenerate the command files:

```bash
python3 skills/switchboard/scripts/route.py --write
```
