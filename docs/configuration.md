# Configuration

One file, `shipkit.toml` at the project root, configures every skill. The installer writes it by
detecting the project, and `/profile` checks each guess against the code. Every table is optional.
A missing table uses defaults, and checks for files that do not exist are skipped.
[shipkit.example.toml](../shipkit.example.toml) is a complete multi-tenant SaaS example.

## The project profile

The `[project]` table decides which checks, kit steps and skill sections apply. A value you set
wins. A value you leave out is detected. Nothing that cannot be detected is assumed.

| Key | Values |
|---|---|
| `kind` | `saas`, `self-hosted`, `app`, `cli`, `library`, `infra`, `container-app` |
| `tenancy` | `none`, `single-user`, `multi-user`, `multi-tenant` |
| `money` | `none`, `payments` |
| `plans` | `none`, `tiers` |
| `auth` | `none`, `local`, `accounts` |
| `surfaces` | any of `api`, `web`, `native`, `desktop`, `cli`, `shell`, `container`, `library` |
| `offline` | `true`, `false` |

A self-hosted tool skips the billing checks. A library skips multi-tenant load tests. A SaaS that
takes payments gets all of them. Skill sections tagged **[money]**, **[multi-tenant]**, **[plans]**
or **[self-hosted]** apply only when the profile matches, and so do kit steps (`needs` in
`kits.toml`, which accepts `!money`) and `ship-check` items (`requires`).

```bash
python3 <skills>/switchboard/scripts/project.py show        # the active profile
python3 <skills>/switchboard/scripts/project.py has money   # exit 0 for yes, 1 for no
python3 <skills>/switchboard/scripts/project.py detect      # the evidence behind each value
```

## Other tables

| Table | What it sets |
|---|---|
| `[stack]` | API, web and native directories |
| `[docsync]` | Docs directory, package changelogs, tracker, registers, naming rules, retired terms |
| `[harden]` | Test matrix and axes files |
| `[open_loops]` | Open questions register |
| `[feature_map]` | Feature catalog, tiers, comparison export |
| `[fanout]` | Agent limit and ports per worktree |
| `[seedbed]` | Path to `seedbed.toml` |
| `[ship_check]` | Path to `ship-check.toml` |
| `[handoff]` | Handoff file, owner label, time zone |
| `[triage]` | Repository URL for code links, time zone |

## Files of their own

Three skills keep larger configs in separate files:

- `seedbed.toml`: seed modules, scenarios and personas. `seedbed` has an `init` command.
- `load-scenario.toml`: traffic mix, thresholds and warmup. `load-sim` has an `init` command.
- `ship-check.toml`: an optional custom launch checklist.
