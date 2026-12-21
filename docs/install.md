# Install

Requirements: `bash` and Python 3.11+ (`tomllib`). Node, `uv`, Docker, or Expo are only needed for
projects that use them. Linux and macOS are supported.

## Choose an install mode

| Mode | Best for | Updates |
|---|---|---|
| Per project (`./shipkit/install.sh <dir>`) | Pinning skills inside one repo or sharing with a team | Re-run the installer |
| Global (`./shipkit/install.sh --global`) | Using shipkit across all your repos via symlinks | `git pull` in the shipkit clone |
| Manual | Custom agent layouts or cherry-picking files | Copy updated folders |

## Into one project

```bash
git clone https://github.com/kshanxs/shipkit
./shipkit/install.sh path/to/your-project            # all layouts: .claude, .agents, and .trae
./shipkit/install.sh path/to/your-project --claude   # Claude Code only (skills + slash commands)
./shipkit/install.sh path/to/your-project --agents   # Cursor / Codex only (skills + AGENTS.md table)
./shipkit/install.sh path/to/your-project --trae     # Trae only
./shipkit/install.sh path/to/your-project --all --link --hooks
```

```mermaid
flowchart LR
    inst["install.sh"] --> claude[".claude/skills/<br/>+ .claude/commands/"]
    inst --> agents[".agents/skills/<br/>+ AGENTS.md table"]
    inst --> trae[".trae/skills/"]
    inst --> toml["shipkit.toml<br/><i>detected from project,<br/>only if missing</i>"]
    inst -. "--hooks" .-> settings[".claude/settings.json<br/>router + docsync stop hook"]
    inst --> check{"every skill and<br/>command resolves?"}
    check -- yes --> ok(["installed"])
    check -- no --> fail(["stops with the fix"])
```

| Option | What it does |
|---|---|
| `--skills a,b` | Install only these skills (`switchboard` and `profile` are always included; kits pull in their members) |
| `--link` | With `--agents`, symlink `.claude` and `.trae` to `.agents/skills` (one copy to update) |
| `--hooks` | Add the router (`UserPromptSubmit`) and `docsync` stop hook to `.claude/settings.json` |
| `--force` | Replace a skill folder shipkit did not install (otherwise it is skipped) |
| `--no-config` | Skip creating `shipkit.toml` |
| `--preset saas` | Write the generic multi-tenant SaaS preset instead of detecting the project |
| `--dry-run` | Show what would change without modifying files |

The installer copies each skill without its `tests/` folder, writes `shipkit.toml` if absent, sets
up slash commands and the `AGENTS.md` table, and finishes by checking that every skill and command
resolves.

Next, ask your agent for `/profile` (or `@profile`): it checks detected values against the code
and asks only what the code cannot determine. Re-run `install.sh` at any time to update.

## Once for every project

```bash
./shipkit/install.sh --global --hooks                  # link skills and commands for this user
python3 shipkit/skills/switchboard/scripts/doctor.py   # check what is installed or missing
```

| Global option | What it does |
|---|---|
| `--claude` | Install links into `~/.claude` (auto-detected when it exists) |
| `--codex` | Install links into `~/.codex` (auto-detected when it exists) |
| `--hooks` | Register hooks (hooks act only inside projects that contain a `shipkit.toml`) |
| `--dry-run` | Preview changes without writing |
| `--uninstall` | Remove links created by `--global` |

Skills are symlinked, so `git pull` updates every project at once. Existing skills you wrote
yourself are never overwritten. Run `doctor.py --json` for machine-readable diagnostics.

## By hand

Copy `skills/<name>/` into `<project>/.claude/skills/` (or `.agents/skills/`, `.trae/skills/`),
copy `skills/switchboard/commands/*.md` into `<project>/.claude/commands/`, and run:

```bash
python3 <project>/.claude/skills/switchboard/scripts/project.py write
```
