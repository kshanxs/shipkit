---
name: stack-container
description: "Conventions and checks for container images and compose files: a .dockerignore before the first build, layers ordered for the cache, package cleanup in the same RUN, multi-stage builds onto slim, distroless or scratch, BuildKit secret mounts instead of ARG or ENV, a non-root USER, exec-form CMD for a clean SIGTERM, base images pinned by digest with automated updates and a scanner, and check_dockerfile.py to hold a Dockerfile to them. Use when writing, reviewing or shrinking a Dockerfile, Containerfile, .dockerignore or compose file; when an image is too big, a rebuild is slow, a secret may be baked into a layer, a container runs as root or takes ten seconds to stop; and when the user says 'Dockerfile', 'docker image', 'container', 'image size', 'multi-stage', 'distroless', 'dockerignore', 'compose', 'Trivy' or 'Docker Scout'."
---

# Container images

Applies to any project with a Dockerfile, Containerfile or compose file (the `container` surface in
`shipkit.toml`). The project's README and build workflow win over this file. The stack skill for the
code inside the image (stack-backend, stack-web, stack-cli) still applies to that code.

## Two facts behind every rule

- **Layers only add.** A file deleted by a later instruction is hidden, not gone. It still takes space
  and anyone who unpacks the image can read it.
- **A change invalidates its layer and every layer after it.** Order instructions from what changes
  least to what changes most.

## The rules

| Rule | What it means |
|---|---|
| `.dockerignore` first | Before the first build, beside the Dockerfile (or `<name>.Dockerfile.dockerignore`). Exclude `.git`, `.env*`, logs, test output, editor folders and local credentials. An allowlist (`*` then `!src/`) is safest |
| Manifests, install, then source | Copy `package.json` and the lockfile (`pyproject.toml` and `uv.lock`, `go.mod` and `go.sum`, ...), install, then `COPY` the source. A source edit then reuses the dependency layer |
| Clean up in the same `RUN` | `apt-get update && apt-get install -y --no-install-recommends <pkg> && rm -rf /var/lib/apt/lists/*`; `apk add --no-cache`. A lone `RUN apt-get update` is cached and goes stale. A cache mount (`--mount=type=cache`) also works |
| Only what runs | No editors, process viewers, database clients or compilers in the final image |
| Multi-stage | Build in a full SDK stage and copy only the artifact (plus CA certificates for HTTPS) into the final stage. A static binary (Go with `CGO_ENABLED=0`, Rust on musl) ships on `scratch` or distroless; Node and Python ship on `-slim` or distroless with no build toolchain |
| Secrets are mounted, never baked | `RUN --mount=type=secret,id=npmrc,target=/app/.npmrc npm ci` (with `WORKDIR /app`), built with `docker build --secret id=npmrc,src=<path to your .npmrc> .`. Never `COPY` a secret or pass it in `ARG` or `ENV`: those stay in the layers and in `docker history`. A secret that ever reached a pushed image is rotated and revoked now, not deleted from the next build |
| Not root | `USER` in the final stage. On `scratch` or distroless there is no `/etc/passwd`, so use a numeric UID (`USER 65532`, or a `:nonroot` distroless tag). Files the app writes go in a folder that user owns |
| Exec form | `CMD ["/app/server"]`, not `CMD /app/server`. Shell form makes `/bin/sh` PID 1, which does not pass SIGTERM on, so `docker stop` waits 10 seconds and kills it; on `scratch` or distroless there is no shell and it does not start. The app itself handles SIGTERM and exits |
| Pinned and kept moving | `FROM image:tag@sha256:...` for repeatable builds, with Dependabot or Renovate to move the digest, a scheduled rebuild even when the code has not changed, and a scan of every build (Docker Scout or Trivy). A pin with no automation freezes known vulnerabilities in place |
| Built by CI | The published image comes from a workflow, not a laptop, and is tagged with the version and the commit |
| Pin bots open pull requests | A scheduled job that writes a new digest straight to the default branch ships every release unreviewed, and a bump pull request opened for review loses to it. Have the job open a pull request, or pause it while a release waits for review |

## Compose files

- Images pinned by digest, as above. `build:` with the same Dockerfile rules.
- `user:` when the image does not set one. No `privileged: true` and no `/var/run/docker.sock` mount
  unless the service exists to drive Docker, and then say so in a comment.
- Secrets from an `env_file` that is git-ignored, or `secrets:`; never inline in the file.
- A `healthcheck`, and `stop_grace_period` long enough for the app's own shutdown.
- Ports bound to `127.0.0.1` unless the service is meant to be reached from the network.

## Check it

Static rules, on every Dockerfile in the project (standard library, no Docker needed):

```bash
python3 <skills dir>/stack-container/scripts/check_dockerfile.py            # or a path; --json, --strict
```

It flags shell-form `CMD`/`ENTRYPOINT`, a root final stage, secret-named `ARG`/`ENV`, copied secret
files, a missing or leaky `.dockerignore`, unpinned bases, package caches left in a layer, a `RUN` that
only deletes, and dependencies installed after `COPY . .`. To accept one on purpose, put
`# check-dockerfile: ignore=<rule> (why)` above that instruction.

On the built image, when Docker is available (say which you could not run):

| Check | Must hold |
|---|---|
| `docker history --no-trunc <image>` | No large leftover layers, package caches or build args holding secrets |
| `docker inspect --format '{{.Config.User}}' <image>` | Not empty, not `root` or `0` |
| `time docker stop <container>` | About a second, not 10 (SIGKILL) |
| `docker scout cves <image>` or `trivy image <image>` | No unpatched critical vulnerabilities, or each one named with its reason |
| Image size before and after | Reported with the change, from `docker image ls` |

**Finish:** a changelog line for the change and the documents it touches (docsync skill:
`check_docs.py --changed`).

**Gate:** `check_dockerfile.py` exits 0 and the image checks that could run pass before the next kit
step. `/ship` reads the same rules in its "Container images" group.
