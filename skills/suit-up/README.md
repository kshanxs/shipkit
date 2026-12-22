# suit-up

**Group:** Break & Test · **Commands:** `/suit`, `/ui`

Audits the visible interface of a web front end for layout, responsive, accessibility and interaction bugs, fixes the ones it finds, and drafts shipkit feedback when it meets a pattern the skill does not list yet. The break kit runs it after bug-sweep when web front-end files changed.

For a page of cards that looks uneven, it measures every page (`scripts/layout_probe.js` in the browser, `scripts/check_layout.py` on the result) and evens them out with [one layout](references/even_layouts.md).

## When to use it

"Fix the UI", "the layout is broken", "this button is in the wrong place", "something looks off", "too much space between the cards", "audit the front end".

## Example

In Claude Code:

```
/ui the settings page header and its dialogs on a phone
```

In Codex, Antigravity, Grok Build or Muse Code, name it in the message: `@ui the settings page header and its dialogs on a phone`.

The full instructions the agent follows are in [SKILL.md](SKILL.md).
