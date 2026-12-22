# profile

**Group:** Docs & Flow · **Commands:** `/profile`, `/configure`

Fills in `shipkit.toml` for the project it is in, so every other skill runs only what fits.

- Detects the kind of project (SaaS, self-hosted, app, CLI, library, infra, container app), its
  tenancy, whether it takes money or sells priced plans, its auth, its surfaces (API, web, mobile,
  desktop, CLI, shell, container, library), whether it works offline, and where the code, docs,
  packages, and ports are.
- Marks each value as detected or a guess, with the files that show it; the agent checks the
  guesses in the code, asks only what the code cannot answer, and writes the file.
- Adds to an existing `shipkit.toml` without changing anything already set.

## When to use it

Once right after installing shipkit, or whenever the project gains a new surface (API, web, mobile,
CLI, container), billing, auth, or tenancy model.

## Example

In Claude Code:

```
/profile
```

In Codex, Antigravity, Grok Build or Muse Code, name it in the message: `@profile` (or `@configure`).

The script directly (lives in `switchboard`, which is always installed, so kits, the autopilot, and
other skills can read the profile too):

```bash
python3 .claude/skills/switchboard/scripts/project.py detect   # what the repository shows
python3 .claude/skills/switchboard/scripts/project.py toml     # the shipkit.toml it would write
python3 .claude/skills/switchboard/scripts/project.py write    # write it (adds only what is missing)
python3 .claude/skills/switchboard/scripts/project.py show     # the profile every skill uses
```

The full instructions the agent follows are in [SKILL.md](SKILL.md).
