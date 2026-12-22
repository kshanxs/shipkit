# Install

You need `bash` and Python 3.11 or later. shipkit runs on Linux and macOS. Node, `uv`, Docker and
Expo are needed only by projects that use them.

## Into one project

Use this to pin the skills in one repository or share them with a team.

```bash
git clone https://github.com/kshanxs/shipkit
./shipkit/install.sh path/to/your-project            # every agent
./shipkit/install.sh path/to/your-project --claude   # Claude Code only
./shipkit/install.sh path/to/your-project --agents   # Codex, Antigravity, Grok Build, Muse Code
```

The installer copies each skill without its tests, adds the slash commands and the `AGENTS.md`
table, and writes `shipkit.toml` when the project has none. It then checks that every skill and
command resolves, and stops with the fix when one does not. Re-run it to update: it also removes the
skills it installed before and no longer ships (a renamed skill), and never a folder it did not install.

| Option | What it does |
|---|---|
| `--skills a,b` | Install only these skills. `switchboard` and `profile` are always included, and a kit brings its members. |
| `--link` | With `--agents`, link the other folders to `.agents/skills`, so there is one copy. |
| `--hooks` | Add the router and the `docsync` stop hook to `.claude/settings.json`. |
| `--force` | Replace a skill folder that shipkit did not install. |
| `--no-config` | Do not create `shipkit.toml`. |
| `--preset saas` | Write the multi-tenant SaaS preset instead of detecting the project. |
| `--dry-run` | Show the changes without making them. |

Then ask your agent for `/profile`. It checks each detected value against the code and asks only
what the code cannot answer.

## Once for every project

```bash
./shipkit/install.sh --global --hooks
python3 shipkit/skills/switchboard/scripts/doctor.py
```

The skills are symlinked into `~/.claude` and `~/.codex`, so `git pull` in the clone updates every
project. After a pull that renames or drops a skill, run it again to remove the old links. Skills you
wrote yourself are never overwritten or removed. Hooks act only in projects that have a
`shipkit.toml`.

| Option | What it does |
|---|---|
| `--claude` | Link into `~/.claude`. On by default when it exists. |
| `--codex` | Link into `~/.codex`. On by default when it exists. |
| `--hooks` | Register the hooks. |
| `--dry-run` | Show the changes without making them. |
| `--uninstall` | Remove the links that `--global` made. |

`doctor.py` lists what is installed and what is missing. Add `--json` for machine-readable output.

## By hand

1. Copy `skills/<name>/` into `<project>/.claude/skills/` or `.agents/skills/`.
2. Copy `skills/switchboard/commands/*.md` into `<project>/.claude/commands/`.
3. Write the profile:

```bash
python3 <project>/.claude/skills/switchboard/scripts/project.py write
```
