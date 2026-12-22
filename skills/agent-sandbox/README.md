# agent-sandbox

**Group:** Agents · **Commands:** `/sbx`, `/isolate`

Run coding agents inside Docker Sandboxes (`sbx` microVMs) so they can work without approval prompts: the run, stop and remove lifecycle, the three walls to configure (filesystem and clone mode, the credential proxy, the network policy), what survives a stop or a remove, MCP servers and kits, and when a container, a microVM or a full VM fits.

## When to use it

Setting up or troubleshooting an isolated environment for an agent, changing sbx network rules or secrets, or deciding how to isolate agent work.

## Example

In Claude Code:

```
/sbx run codex on this repo with a locked-down network and only the npm registry allowed
```

In Codex, Antigravity, Grok Build or Muse Code, name it in the message: `@sbx run codex on this repo with a locked-down network`.

The full instructions the agent follows are in [SKILL.md](SKILL.md).
