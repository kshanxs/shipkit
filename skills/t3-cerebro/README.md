# t3-cerebro

**Group:** Agents · **Command:** `/cerebro`

Picks the provider, model and effort level for each T3 Code subagent. It reads every provider's quota,
compares how good each model is at that type of work, and takes the cheapest choice that is good
enough and has quota left. Your own checked results and run times are stored on your machine and
improve the next pick.

It works only in [T3 Code](https://t3.codes), with whichever providers you have there: Claude, Codex,
Antigravity, Grok Build, Muse Code and others.

## When to use it

Before any work goes to a subagent. With its hook installed, it checks every delegation by itself.
Without the hook, the agent starts it from its description, or you ask for it.

| Agent running the thread | Automatic check |
|---|---|
| Claude Code | `cerebro.py hooks install --agent claude` |
| Codex | `cerebro.py hooks install --agent codex`, then approve it with `/hooks` |
| Antigravity | `cerebro.py hooks install --agent antigravity` |
| Grok Build | `cerebro.py hooks install --agent grok`, not needed when the Claude Code hook is installed |
| Muse Code | None: its hook format is not documented |

`--file` writes to another settings file, for an agent that runs with its own config folder.

## Example

In Claude Code, Antigravity or Grok Build:

```
/cerebro split this refactor across the agents that have quota
```

In Codex or Muse Code, name it in the message: `@cerebro which model should review this?`. "To me, my
X-Men" works in all of them.

The script directly (paths shown for a `.claude/skills` install; use `.agents/skills` for the others):

```bash
python3 .claude/skills/t3-cerebro/scripts/cerebro.py status
python3 .claude/skills/t3-cerebro/scripts/cerebro.py pick --task code
python3 .claude/skills/t3-cerebro/scripts/cerebro.py results
```

The full instructions the agent follows are in [SKILL.md](SKILL.md).
