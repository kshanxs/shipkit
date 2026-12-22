# stack-container

**Group:** Build · **Commands:** `/docker`, `/container`

Conventions and checks for container images and compose files: small images, fast rebuilds, no secrets in layers, a non-root user, a clean shutdown, and base images pinned by digest and kept up to date. `scripts/check_dockerfile.py` holds every Dockerfile in the project to the rules.

## When to use it

Writing, reviewing or shrinking a Dockerfile, `.dockerignore` or compose file; a slow rebuild, a bloated image, a container that runs as root or takes ten seconds to stop.

## Example

In Claude Code:

```
/docker shrink the API image and make it stop cleanly
```

In Codex, Antigravity, Grok Build or Muse Code, name it in the message: `@docker shrink the API image and make it stop cleanly`.

The full instructions the agent follows are in [SKILL.md](SKILL.md).
