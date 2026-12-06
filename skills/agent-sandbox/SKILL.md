---
name: agent-sandbox
description: "Run autonomous coding agents (Claude Code, Codex, Cursor, Gemini and others) inside Docker Sandboxes, the sbx microVMs with their own kernel and Docker engine: the prerequisites, the run, stop and remove lifecycle, the three walls to configure and audit (filesystem mounts and clone mode, the credential proxy, the network policy), what survives a stop and a remove, MCP servers and kits, and when a container, a microVM or a full VM is the right boundary. Use when setting up or troubleshooting an isolated environment for an agent, letting an agent run without approval prompts, managing sbx network rules, secrets, kits or MCP servers, or choosing how to isolate agent work; and when the user says 'sandbox', 'sbx', 'Docker Sandboxes', 'microVM', 'isolate the agent', 'YOLO mode', 'skip permissions' or 'network allowlist'."
---

# Agent sandboxes (Docker Sandboxes, `sbx`)

Applies to any project whose agents should run with prompts off, or on code you do not fully trust.
The sandbox is the security boundary: each one is a microVM with its own Linux kernel, filesystem,
network stack and Docker engine, so the agent inside can run without approval prompts and can use
Docker without the host's socket or `--privileged`.

`sbx` moves fast. Commands here match Docker's reference as of 2026-12; run `sbx <command> --help`
before relying on a flag, and treat anything marked experimental there as subject to change.

## Before the first run

- Hardware virtualization: Apple Silicon on macOS, KVM on Linux (`ls /dev/kvm`), Windows Hypervisor
  Platform on Windows. Inside a VM (Proxmox, a cloud VM), nested virtualization must be on in the host.
  Docker Desktop and a host Docker Engine are not needed.
- Install the `sbx` CLI from Docker's documentation, then `sbx login`. `sbx diagnose` reports what is missing.
- Choose the network preset once, before the first run, so it is a decision and not a prompt:
  `sbx policy init balanced` (see the network wall).

## Lifecycle

```bash
cd <the one project folder the agent may change>
sbx run --name <name> claude                 # mounts the current folder read-write; the agent is claude, codex, ...
sbx run --name <name> claude . ../docs:ro    # extra folders: read-only with :ro
sbx run -d --name <name> claude              # start it and return, without a session
sbx run --name <name>                        # reattach: a new agent session (resume the chat in the agent, e.g. /resume)
sbx ls                                       # sandboxes, status, ports, workspace
sbx                                          # (or sbx tui) the dashboard
sbx stop <name>                              # stop, keep everything
sbx rm <name>                                # delete the sandbox and everything inside it
```

Pass the agent's own arguments after `--` (`sbx run claude -- --continue`). Options that shape the VM
(`--clone`, `--publish`, `--mount`, `--cpus`, `--memory`) are set when the sandbox is created and are
ignored on reattach: to change one, remove the sandbox and create it again.

## The three walls

Configure all three, and check them before calling a sandbox safe.

### 1. Filesystem

The agent sees only the folders passed to `sbx run`, read-write unless marked `:ro`. Pass one project
folder, never a home folder or a parent of several projects.

`--clone` gives the agent a private clone of the repository instead of the host working tree, so its
commits never touch your checkout. It can still read everything in the repository. `sbx rm` deletes
that clone with every commit you have not taken out, so push a branch or fetch the commits first.

### 2. Credentials

Real keys never enter the VM. A proxy on the host swaps placeholders for real credentials on
outbound requests, so the agent sees values like `ANTHROPIC_API_KEY=proxy-managed`.

```bash
sbx secret set github --command 'gh auth token'       # stores the command, run on the host when needed
sbx secret set-custom --host api.example.com --env EXAMPLE_KEY --placeholder ...   # experimental; see --help
```

Built-in model providers work with no setup (or with the agent's own login inside the sandbox, whose
token stays on the host). A request that bypasses the proxy gets no credential: when an API answers
401 inside the sandbox, `sbx policy log` shows which path the request took.

### 3. Network

All outbound TCP (HTTP, HTTPS, SSH) goes through the host proxy. ICMP is blocked; UDP is experimental.

| Preset | `sbx policy init` | Use |
|---|---|---|
| Open | `allow-all` | Never for an agent with prompts off |
| Balanced | `balanced` | The default choice: deny by default, with a baseline list of AI providers, package registries, code hosts, container registries and cloud services. Anything else waits for your approval |
| Locked down | `deny-all` | Untrusted code, or work that needs nothing outside |

```bash
sbx policy ls --wide                                           # every rule, with its id
sbx policy allow network --sandbox <name> api.example.com      # one sandbox; omit --sandbox for all
sbx policy allow network api.example.com --method GET --path '/v1/**'
sbx policy deny network --sandbox <name> uploads.example.com   # a deny always wins
sbx policy rm network --sandbox <name> --resource api.example.com   # or --id <rule id>
sbx policy check network api.example.com                       # what would happen, by host
sbx policy log                                                 # what the sandbox tried to reach
```

Allow the narrowest rule that works: one host, one sandbox, the methods and paths it needs. Review
`sbx policy log` after a long unattended run.

## What survives

| Event | Kept | Lost |
|---|---|---|
| `sbx stop`, then start | Mounted project files, installed packages, pulled images, configuration, published ports | Containers that were running inside the sandbox's Docker engine (start them again) |
| `sbx rm` | The host folders that were mounted | Everything inside: packages, images, the agent's chat history, and a `--clone` repository with its unfetched commits |

## Watch out

- **MCP servers.** `sbx mcp add` registers a server and `sbx mcp load` gives it to a sandbox. Before
  loading one, run `sbx mcp inspect <server>` and find out where it runs: a local stdio server runs
  with whatever access its process has, outside the walls above. Load only servers you would let the
  agent use on the host.
- **SSH and Git credentials.** Check what the sandbox can sign with (`ssh-add -l` inside it). If the
  host's SSH agent is reachable, a prompt-injected agent can sign with your keys; the network policy
  then decides which hosts that reaches. Prefer a scoped token through `sbx secret set` over SSH keys.
- **Shared skills.** `--skills` sets the shared skills store to `off`, `readonly` (the default) or
  `readwrite`. Keep it read-only so one sandbox cannot rewrite the instructions another agent loads.
- **Resources.** Each sandbox carries a kernel, a Docker engine and an image cache: more memory and
  disk than a container. Set `--cpus` and `--memory` when several run at once, and check `sbx df`.
- **Experimental parts.** Custom kits (`--kit`, `sbx kit`), `sbx secret set-custom`, `sbx setup` and
  cloud sandboxes (`--cloud`, billed by Docker) change between releases.

## Parallel agents

With fanout, give each worktree its own sandbox: `sbx run --name <run>-<task> <agent>` from inside
that worktree, so every agent sees only its own checkout. `--clone` is not needed there: the worktree
already separates the work.

## Container, microVM or full VM

| Workload | Choose | Why |
|---|---|---|
| Packaging an app, short jobs, many services, code you trust | Container (stack-container) | Least overhead; shares the host kernel, which is fine without nested Docker |
| An autonomous agent with a shell, tools and its own Docker | MicroVM (`sbx`) | Own kernel and Docker engine, no host socket, no `--privileged` |
| Long-running infrastructure (a Docker host, a hypervisor guest) | Full VM | Built for persistent multi-service hosts, not for workspaces that come and go |

## Done means

- `sbx ls` shows the sandbox with only the intended workspace.
- `sbx policy ls --wide` holds only the rules you meant, scoped to the sandbox where they apply.
- No real key is visible inside the sandbox (`env`, the agent's config files).
- Every MCP server loaded into it has been inspected.
