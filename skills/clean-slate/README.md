# clean-slate

**Group:** Docs & Flow · **Command:** `/clean`

Clean Slate frees disk space without losing work. It finds what fills the disk, proves that a folder
has another copy and that nothing runs from it, uploads what exists nowhere else, and deletes only
what you agreed to.

## When to use it

When a disk is full or getting there, or when you want an old project off a machine. It works on macOS
and Linux, on the machine your agent runs on and on others.

| Where the disk is | How it runs |
|---|---|
| The machine the agent runs on | Directly |
| A machine you reach over SSH | The script is sent over SSH. Nothing is installed there |
| A linked T3 Code machine | A child task on that machine |

## Example

```
/clean my laptop is full, what can go?
/clean remove the old shop project from this machine, but upload it first
```

The script directly (paths shown for a `.claude/skills` install):

```bash
python3 .claude/skills/clean-slate/scripts/clean_slate.py scan
python3 .claude/skills/clean-slate/scripts/clean_slate.py check ~/projects/shop
python3 .claude/skills/clean-slate/scripts/clean_slate.py clear pnpm gradle          # a dry run
python3 .claude/skills/clean-slate/scripts/clean_slate.py clear pnpm gradle --yes
ssh <host> python3 - scan < .claude/skills/clean-slate/scripts/clean_slate.py
```

It knows the caches of pnpm, npm, npx, Bun, Yarn, uv, pip, Gradle, Cargo, Go, Homebrew, CocoaPods and
Xcode, and Docker's unused images and build cache. It never clears Docker volumes. Windows is not
supported.

The full instructions the agent follows are in [SKILL.md](SKILL.md).
