# Developing shipkit

Run these from the repository root:

```bash
uv run pytest                                         # skill, installer and layout tests
python3 skills/switchboard/scripts/route.py --check   # skills.toml matches the command files
python3 skills/switchboard/scripts/route.py --write   # regenerate them after editing skills.toml
```

CI runs the first two on Python 3.11 and 3.13 for every push and pull request.

## Layout

```text
install.sh              per-project and --global installer
shipkit.example.toml    full config example
docs/                   these guides
skills/<name>/          SKILL.md, README.md, scripts/, references/, tests/
tests/                  layout and installer tests
```

## Rules the tests hold

- Every skill folder has a `SKILL.md` whose frontmatter has a `name` and a `description` of 80 to
  1024 characters, a `README.md`, an entry in `skills/switchboard/skills.toml` and its command files.
- [skills.md](skills.md) links every skill as `[<name>](../skills/<name>/)`, shows its first
  command, and has the `Build`, `Break & Test`, `Docs & Flow`, `Agents` and `Kits` headings.
- Scripts in `skills/*/scripts/` import only the standard library.
- No tracked file holds a home path, a host name, a private key or a private project term. To check
  your own terms, set `SHIPKIT_PRIVATE_TERMS` to a file with one term per line.

## Rules for every change

- Only the root `README.md` may use emoji.
- Log the change under `## [Unreleased]` in [CHANGELOG.md](../CHANGELOG.md).

[CONTRIBUTING.md](../CONTRIBUTING.md) covers issue forms and pull requests.
