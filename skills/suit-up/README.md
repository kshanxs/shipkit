# suit-up

**Group:** Break & Test · **Commands:** `/suit`, `/ui`

Suit Up audits the visible interface of a web front end and fixes what it finds. It measures every page in headless Chromium at desktop and phone widths (`scripts/walk.cjs`, then `scripts/check_layout.py`): text squeezed to one letter a line, a page wider than the phone, tap targets under 40 px, controls with no name, tiny text, and uneven cards and gaps. It then looks for what a number cannot show, such as grouping, states and focus order. The break kit runs it after bug-sweep when web front-end files changed.

For a page of cards that looks uneven, it evens them out with [one layout](references/even_layouts.md).

## When to use it

"Suit up", "fix the UI", "the layout is broken", "this button is in the wrong place", "something looks off", "too much space between the cards", "the text wraps one letter per line", "audit the front end".

## Example

In Claude Code:

```
/suit the settings page header and its dialogs on a phone
```

In Codex, Antigravity, Grok Build or Muse Code, name it in the message: `@suit the settings page header and its dialogs on a phone`.

The full instructions the agent follows are in [SKILL.md](SKILL.md).
