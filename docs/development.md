# Developing shipkit

Run the full test suite and router check from the repository root:

```bash
uv run pytest                                           # all skill tests, installer, and layout rules
python3 skills/switchboard/scripts/route.py --check     # verify skills.toml matches shipped commands
python3 skills/switchboard/scripts/route.py --write     # regenerate commands after editing skills.toml
```

CI runs both commands on Python 3.11 and 3.13 for every push and pull request.

## Repository layout

```text
shipkit/
├── install.sh          # per-project and --global installer
├── shipkit.example.toml
├── docs/               # reference guides (no emoji)
├── skills/             # 26 skills + 4 kits + autopilot (31 folders)
│   └── <name>/
│       ├── SKILL.md    # agent instructions with frontmatter
│       ├── README.md   # human summary
│       ├── scripts/    # Python 3.11+ stdlib only
│       ├── references/ # optional deep-dive guides
│       └── tests/      # optional pytest suite
└── tests/              # layout, install, and global-install checks
```

## Rules enforced by tests and review

- Every skill folder has `SKILL.md` (with `name` and `description` frontmatter between 80 and 1024
  characters), a `README.md`, a `switchboard/skills.toml` entry, and shipped slash command files.
- The root [README.md](../README.md) lists every skill link (`[<name>](skills/<name>/)`), its
  primary command, and the `Build`, `Break & Test`, `Docs & Flow`, and `Kits` headings.
- All scripts under `skills/*/scripts/*.py` use the Python standard library only.
- No home paths, hostnames, private key shapes, or private project terms appear in tracked files.
  Set `SHIPKIT_PRIVATE_TERMS` to a file of terms (one per line) to check your own list locally.
- Only the root `README.md` may use emoji; every other document may not.
- Log each change under `## [Unreleased]` in [CHANGELOG.md](../CHANGELOG.md).

See [CONTRIBUTING.md](../CONTRIBUTING.md) for issue forms, generic-rule guidelines, and pull
request steps.
