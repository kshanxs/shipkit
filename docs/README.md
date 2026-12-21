# shipkit docs

The reference documentation behind the root [README](../README.md). shipkit ships **26 skills**,
**4 composable kits**, an **autopilot**, and **25 dependency-free Python 3.11+ scripts**. Each
skill's own instructions live under [skills/](../skills/).

## Recommended reading order

1. [Install](install.md) — set up shipkit for one project or globally across every project.
2. [Configuration](configuration.md) — understand `shipkit.toml` and the `[project]` profile.
3. [Kits and the autopilot](kits.md) — run whole groups with one command, or let `/shipkit` choose.
4. [Slash commands](commands.md) — look up all 54 commands and aliases by group.

## All guides

| Page | What it covers |
|---|---|
| [Install](install.md) | Per-project, global, and manual setup, installer options, and `doctor.py` |
| [Configuration](configuration.md) | `shipkit.toml`, the `[project]` profile, and per-skill config files |
| [Kits and the autopilot](kits.md) | How kits plan, skip, and block steps, and how `/shipkit` decides |
| [How the skills work](how_it_works.md) | Architecture, skill groups, hand-offs, and switchboard routing diagrams |
| [Slash commands](commands.md) | Every short name and alias across all 31 skills and kits |
| [Self-improvement](self_improvement.md) | How lessons from real work become skill improvements, privacy rules, and untrusted-content checks |
| [Development](development.md) | Running tests, layout invariants, and working on shipkit itself |

## Project files

| File | Purpose |
|---|---|
| [CHANGELOG.md](../CHANGELOG.md) | Notable changes, formatted with Keep a Changelog |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | How to report bugs, share field reports, and send pull requests |
| [SECURITY.md](../SECURITY.md) | Private vulnerability reporting policy |
| [shipkit.example.toml](../shipkit.example.toml) | Full `shipkit.toml` reference (multi-tenant SaaS preset) |
