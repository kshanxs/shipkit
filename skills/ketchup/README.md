# ketchup

**Group:** Docs & Flow · **Commands:** `/ketchup`, `/catchup`

Catches you up on a thread or branch in plain words: what changed since your last message (or since
the branch split, for an old thread), whether the work is still needed, and every call waiting on
you with a pick, the evidence and the risk. It changes nothing until you approve. Then it either
drops the work (closes its own PRs, tells whoever replaced it, cleans up what it started) or
continues it (pushes a rebase it already checked).

`scripts/ketchup.py gather` reads the facts live from git and `gh` as JSON, including a trial rebase
in a throwaway worktree, so the report never rests on memory.

## When to use it

Coming back to a chat after the agent worked alone, or to an old thread or branch you no longer
remember. For the session-to-session memory file, use `handoff`; ketchup reads it but never writes it.

## Example

In Claude Code:

```
/ketchup
```

In Codex, Antigravity, Grok Build or Muse Code, say "catch me up" or write `@ketchup`.

The full instructions the agent follows are in [SKILL.md](SKILL.md).
