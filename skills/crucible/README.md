# crucible

**Group:** Agents · **Commands:** `/crucible`

An opt-in multi-agent workflow named after the vessel that tests metal under heat. The ask is split into independent tasks; the evals and the verifier's brief are written before any worker starts; workers build in parallel in their own worktrees (fanout); a separate verifier and a judge gate every task; a failed task is retried from its failure report, three times at most; and each lesson is written down as a rule.

## When to use it

A large ask with two or more independent parts that you want built and verified in parallel. It is never started by the autopilot or the kits, and it is not for a single contained change.

## Example

In Claude Code:

```
/crucible build CSV export and the audit log, then verify both
```

In Codex, Antigravity, Grok Build or Muse Code, name it in the message: `@crucible build CSV export and the audit log`.

The full instructions the agent follows are in [SKILL.md](SKILL.md).
