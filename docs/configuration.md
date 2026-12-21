# Configuration

One file, `shipkit.toml`, at the project root configures every skill. The installer creates it
automatically by detecting your repository (`project.py write`), and `/profile` verifies each
guess against the code. See [shipkit.example.toml](../shipkit.example.toml) for a complete
multi-tenant SaaS preset.

## The project profile

The `[project]` table controls which checks, kit steps, and skill sections apply. Any value set
explicitly wins; any value omitted is detected from the repository; nothing undetected is assumed.

| Key | Values |
|---|---|
| `kind` | `saas`, `self-hosted`, `app`, `cli`, `library`, `infra`, `container-app` |
| `tenancy` | `none`, `single-user`, `multi-user`, `multi-tenant` |
| `money` | `none`, `payments` |
| `plans` | `none`, `tiers` (priced plans) |
| `auth` | `none`, `local`, `accounts` |
| `surfaces` | any of `api`, `web`, `native`, `desktop`, `cli`, `shell`, `container`, `library` |
| `offline` | `true`, `false` |

With this profile, a self-hosted tool skips billing checks, a library skips multi-tenant load
testing, and a SaaS with payments gets the full suite. Kit steps (`needs` in `kits.toml`, which
also accepts negation such as `!money`), `ship-check` items (`requires`), and skill sections tagged
**[money]**, **[multi-tenant]**, **[plans]**, or **[self-hosted]** apply only when the profile
matches.

```bash
python3 <skills>/switchboard/scripts/project.py show        # print the active profile
python3 <skills>/switchboard/scripts/project.py has money   # exit 0 (yes) or 1 (no)
python3 <skills>/switchboard/scripts/project.py detect      # show detection evidence
```

## Tables and per-skill files

```mermaid
flowchart LR
    toml["shipkit.toml"] --> proj["[project]<br/>kind, tenancy, money, plans"]
    toml --> stack["[stack]<br/>api, web, native dirs"]
    toml --> docsync["[docsync]<br/>docs, packages, registers"]
    toml --> hardent["[harden]<br/>matrix and axes"]
    toml --> loopst["[open_loops]<br/>register"]
    toml --> more["other skill tables<br/>missing = defaults"]
    seedt["seedbed.toml"] --> seedbed["seedbed"]
    loadt["load-scenario.toml"] --> loadsim["load-sim"]
    shipt["ship-check.toml"] --> shipc["ship-check"]
```

| Table | Purpose |
|---|---|
| `[project]` | Project kind, tenancy, money, plans, auth, surfaces, offline |
| `[stack]` | Directories for API, web, and native code |
| `[docsync]` | Docs directory, package changelogs, tracker, registers, naming rules, stale terms |
| `[harden]` | Test matrix and axes file paths |
| `[open_loops]` | Open questions register path |
| `[feature_map]` | Feature catalog, tier list, comparison export |
| `[fanout]` | Parallel agent limit and per-worktree port assignments |
| `[seedbed]` | Path to `seedbed.toml` |
| `[ship_check]` | Path to optional `ship-check.toml` |
| `[handoff]` | Handoff file path, owner label, timezone |
| `[triage]` | Repository URL for code links and timezone |

Every table is optional: omitting a table falls back to defaults, and checks for files that do not
exist are skipped.

Three skills keep larger structured configs in their own files:

- `seedbed.toml` — seed modules, scenarios, and personas (`seedbed` ships an `init` command).
- `load-scenario.toml` — traffic mix, thresholds, and warmup (`load-sim` ships an `init` command).
- `ship-check.toml` — optional custom launch-readiness checklist.
