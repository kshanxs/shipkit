#!/usr/bin/env python3
"""Check Dockerfiles and their .dockerignore against the stack-container rules.

    check_dockerfile.py [PATH ...] [--json] [--strict]

PATH is a Dockerfile or a folder to search (default: the current folder). Exit 0 when no rule
fails, 1 when one does (with --strict, warnings fail too), 2 on wrong usage or no Dockerfile.

Rules (error unless marked warn):
  shell-form             CMD or ENTRYPOINT of the final stage in shell form
  root-user              the final stage runs as root (no USER, or USER root / 0)
  secret-in-build-arg    ARG or ENV named like a secret (token, password, key)
  secret-file-copied     COPY or ADD of .env, a private key, .npmrc, .netrc or credentials
  dockerignore           no .dockerignore in the build context, or one that lets .git or .env in
                         (warn when the Dockerfile copies only named files, not the whole context)
  unpinned-base     warn FROM by tag instead of @sha256 digest
  package-cache     warn apt or apk without cleanup in the same RUN, or a lone apt-get update
  delete-in-later-layer
                    warn a RUN that only deletes: the files stay in the earlier layer
  cache-order       warn dependencies installed after the whole source is copied

Accept a finding on purpose with a comment above the instruction it names:
  # check-dockerfile: ignore=unpinned-base (why)
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

ERROR, WARN = "error", "warn"
SEVERITY = {
    "shell-form": ERROR,
    "root-user": ERROR,
    "secret-in-build-arg": ERROR,
    "secret-file-copied": ERROR,
    "dockerignore": ERROR,
    "unpinned-base": WARN,
    "package-cache": WARN,
    "delete-in-later-layer": WARN,
    "cache-order": WARN,
}

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "vendor",
    "dist",
    "build",
    "__pycache__",
}
IGNORE_RE = re.compile(r"#\s*check-dockerfile:\s*ignore=([\w,-]+)")
HEREDOC_RE = re.compile(r"<<-?\s*[\"']?(\w+)[\"']?")
SECRET_NAME_RE = re.compile(
    r"(^|_)(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|PRIVATE_KEY|ACCESS_KEY|CREDENTIALS?)($|_)(?!.*(FILE|PATH|DIR|NAME|URL)$)",
    re.IGNORECASE,
)
SECRET_FILE_RE = re.compile(
    r"(^|/)(\.env(\.[\w-]+)?|id_(rsa|ed25519|ecdsa|dsa)|[^/]*\.(pem|key|p12|pfx)|\.npmrc|\.pypirc|\.netrc|credentials\.json|\.aws|\.ssh)$"
)
SAFE_FILE_RE = re.compile(r"\.(example|sample|template|dist)$")
DEPS_RE = re.compile(
    r"\b(npm (ci|install|i)\b|yarn( install)?\s*($|&&|;)|pnpm (install|i)\b|bun install|pip3? install\b|uv sync|poetry install|"
    r"go mod download|bundle install|cargo (fetch|build)|composer install|mvn |gradle )"
)


@dataclass
class Instruction:
    line: int
    cmd: str
    args: str
    ignores: set[str] = field(default_factory=set)


@dataclass
class Stage:
    image: str
    alias: str
    instructions: list[Instruction]


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    severity: str
    message: str


# ── parsing ──────────────────────────────────────────────────────────────────


def parse(text: str) -> list[Instruction]:
    lines = text.splitlines()
    out: list[Instruction] = []
    ignores: set[str] = set()
    i = 0
    while i < len(lines):
        raw = lines[i].strip()
        if not raw or raw.startswith("#"):
            if m := IGNORE_RE.search(raw):
                ignores |= set(m.group(1).split(","))
            i += 1
            continue
        start, parts = i, []
        while True:
            part = lines[i].rstrip()
            if (
                part.strip().startswith("#") and parts
            ):  # comments inside a continuation are dropped
                i += 1
                continue
            if part.endswith("\\"):
                parts.append(part[:-1])
                i += 1
                if i >= len(lines):
                    break
                continue
            parts.append(part)
            i += 1
            break
        joined = " ".join(p.strip() for p in parts)
        cmd, _, args = joined.partition(" ")
        if m := HEREDOC_RE.search(
            args
        ):  # the heredoc body is the instruction's input, not instructions
            body = []
            while i < len(lines) and lines[i].strip() != m.group(1):
                body.append(lines[i])
                i += 1
            i += 1
            args = args + "\n" + "\n".join(body)
        out.append(Instruction(start + 1, cmd.upper(), args.strip(), ignores))
        ignores = set()
    return out


def stages(instructions: list[Instruction]) -> list[Stage]:
    out: list[Stage] = []
    for ins in instructions:
        if ins.cmd == "FROM":
            words = [w for w in ins.args.split() if not w.startswith("--")]
            image = words[0] if words else ""
            alias = words[2] if len(words) >= 3 and words[1].lower() == "as" else ""
            out.append(Stage(image, alias.lower(), [ins]))
        elif out:
            out[-1].instructions.append(ins)
    return out


def flag_free(args: str) -> list[str]:
    try:
        words = shlex.split(args, comments=False)
    except ValueError:
        words = args.split()
    return [w for w in words if not w.startswith("--")]


def commands(run_args: str) -> list[str]:
    body = re.sub(r"--mount=\S+\s*", "", run_args)
    return [c.strip() for c in re.split(r"&&|;|\n|\|\|", body) if c.strip()]


# ── rules ────────────────────────────────────────────────────────────────────


def user_of(
    stage: Stage, by_alias: dict[str, Stage], seen: frozenset[str] = frozenset()
) -> tuple[str, int]:
    """The user the stage runs as, and the line that decides it."""
    for ins in reversed(stage.instructions):
        if ins.cmd == "USER":
            return ins.args.split(":")[0].strip(), ins.line
    base = stage.image.lower()
    if base in by_alias and base not in seen:
        return user_of(by_alias[base], by_alias, seen | {base})
    if re.search(r"[:-]nonroot\b", base):
        return "nonroot", stage.instructions[0].line
    if (
        "$" in base
    ):  # FROM ${BASE}: the user comes from an image this file does not name
        return "unknown", stage.instructions[0].line
    return "", stage.instructions[0].line


def check_text(text: str, path: str) -> list[Finding]:
    found: list[Finding] = []
    all_ins = parse(text)
    stage_list = stages(all_ins)
    if not stage_list:
        return found
    by_alias = {s.alias: s for s in stage_list if s.alias}

    def add(ins: Instruction, rule: str, message: str) -> None:
        if rule not in ins.ignores:
            found.append(Finding(path, ins.line, rule, SEVERITY[rule], message))

    for stage in stage_list:
        first = stage.instructions[0]
        image = stage.image
        if (
            image.lower() != "scratch"
            and image.lower() not in by_alias
            and "$" not in image
            and "@sha256:" not in image
        ):
            add(
                first,
                "unpinned-base",
                f"{image} is a mutable tag: pin it by digest (image@sha256:...) and let Dependabot or Renovate move it",
            )
        copied_all = False
        for ins in stage.instructions[1:]:
            if ins.cmd in ("ARG", "ENV"):
                words = flag_free(ins.args)
                first_word = words[0] if words else ""
                # ENV KEY value (old form) names one variable; ARG and ENV KEY=value name every KEY=
                names = (
                    [first_word]
                    if (ins.cmd == "ENV" and "=" not in first_word)
                    else [w.split("=")[0] for w in words]
                )
                for name in names:
                    if SECRET_NAME_RE.search(name):
                        add(
                            ins,
                            "secret-in-build-arg",
                            f"{ins.cmd} {name} stays in the image history: use RUN --mount=type=secret",
                        )
                        break
            elif ins.cmd in ("COPY", "ADD"):
                words = flag_free(ins.args)
                if any(w.startswith("--from") for w in ins.args.split()):
                    continue
                sources = words[:-1]
                for src in sources:
                    if SECRET_FILE_RE.search(
                        src.rstrip("/")
                    ) and not SAFE_FILE_RE.search(src):
                        add(
                            ins,
                            "secret-file-copied",
                            f"{src} is a secret: it stays in the layer even if deleted later; mount it with --mount=type=secret",
                        )
                        break
                if any(s.rstrip("/") in (".", "./") for s in sources):
                    copied_all = True
            elif ins.cmd == "RUN":
                cmds = commands(ins.args)
                body = ins.args
                cached = "--mount=type=cache" in body
                if (
                    re.search(r"\bapt-get\b.*\binstall\b|\bapt\b\s+install\b", body)
                    and "/var/lib/apt/lists" not in body
                    and not cached
                ):
                    add(
                        ins,
                        "package-cache",
                        "apt install without `rm -rf /var/lib/apt/lists/*` in the same RUN: the package lists stay in this layer",
                    )
                elif re.search(r"\bapt-get\s+update\b", body) and not re.search(
                    r"\binstall\b", body
                ):
                    add(
                        ins,
                        "package-cache",
                        "apt-get update in its own RUN is cached and goes stale: chain update, install and cleanup in one RUN",
                    )
                if (
                    re.search(r"\bapk\s+add\b", body)
                    and "--no-cache" not in body
                    and "/var/cache/apk" not in body
                    and not cached
                ):
                    add(
                        ins,
                        "package-cache",
                        "apk add without --no-cache keeps the index in the layer",
                    )
                if cmds and all(c.startswith("rm ") for c in cmds):
                    add(
                        ins,
                        "delete-in-later-layer",
                        "a RUN that only deletes shrinks nothing: the files stay in the earlier layer; delete in the RUN that made them, or use a build stage",
                    )
                if copied_all and DEPS_RE.search(body):
                    add(
                        ins,
                        "cache-order",
                        "dependencies install after `COPY . .`, so every source change reinstalls them: copy the manifests and install first",
                    )
                    copied_all = False

    final = stage_list[-1]
    for ins in final.instructions:
        if ins.cmd in ("CMD", "ENTRYPOINT") and not ins.args.lstrip().startswith("["):
            add(
                ins,
                "shell-form",
                f'{ins.cmd} in shell form runs /bin/sh as PID 1, which does not pass SIGTERM on (and scratch or distroless has no shell): write {ins.cmd} ["..."]',
            )
    user, line = user_of(final, by_alias)
    if user.lower() in ("", "root", "0"):
        anchor = next(
            (i for i in final.instructions if i.line == line), final.instructions[0]
        )
        add(
            anchor,
            "root-user",
            "the final stage runs as root: add USER (a fixed numeric UID such as 65532 on scratch or distroless)",
        )
    return found


def ignore_file(dockerfile: Path) -> Path | None:
    """The ignore file Docker would read: <name>.dockerignore beside it, else .dockerignore in the
    build context, which is the Dockerfile's folder or one above it up to the repository root."""
    own = dockerfile.with_name(dockerfile.name + ".dockerignore")
    if own.exists():
        return own
    for folder in [dockerfile.resolve().parent, *dockerfile.resolve().parents]:
        if (folder / ".dockerignore").exists():
            return folder / ".dockerignore"
        if (folder / ".git").exists():
            break
    return None


def covers(patterns: list[str], name: str) -> bool:
    for p in patterns:
        p = p.strip().lstrip("/").removeprefix("**/").rstrip("/")
        if (
            p in ("*", "**", name)
            or (p.endswith("*") and name.startswith(p[:-1]))
            or (p.startswith("*") and name.endswith(p[1:]))
        ):
            return True
    return False


def check(path: Path) -> list[Finding]:
    text = path.read_text(errors="replace")
    found = check_text(text, str(path))
    first = next(iter(parse(text)), None)
    if first is None or "dockerignore" in first.ignores:
        return found
    # copying the whole context bakes whatever the ignore file lets in; named files only send it to the builder
    whole = any(
        s.rstrip("/") in (".", "./", "")
        for i in parse(text) if i.cmd in ("COPY", "ADD") and "--from" not in i.args
        for s in flag_free(i.args)[:-1]
    )  # fmt: skip
    severity = ERROR if whole else WARN
    ignore = ignore_file(path)
    if ignore is None:
        found.insert(
            0,
            Finding(
                str(path),
                first.line,
                "dockerignore",
                severity,
                "no .dockerignore in the build context: .git, .env and logs go into it",
            ),
        )
    else:
        patterns = [
            ln
            for ln in ignore.read_text().splitlines()
            if ln.strip() and not ln.startswith(("#", "!"))
        ]
        missing = [n for n in (".git", ".env") if not covers(patterns, n)]
        if missing:
            found.insert(
                0,
                Finding(
                    str(path),
                    first.line,
                    "dockerignore",
                    severity,
                    f"{ignore.name} lets {', '.join(missing)} into the build context",
                ),
            )
    return found


def is_dockerfile(p: Path) -> bool:
    n = p.name
    if n.endswith(".dockerignore"):
        return False
    return (
        n in ("Dockerfile", "Containerfile")
        or n.startswith("Dockerfile.")
        or n.lower().endswith(".dockerfile")
    )


def find(root: Path) -> list[Path]:
    out = []
    for p in root.rglob("*"):
        rel = p.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel[:-1]):
            continue
        if p.is_file() and is_dockerfile(p):
            out.append(p)
    return sorted(out, key=lambda p: p.relative_to(root).as_posix())


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "paths", nargs="*", type=Path, help="Dockerfiles or folders (default: .)"
    )
    ap.add_argument("--json", action="store_true", help="one JSON document on stdout")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    args = ap.parse_args(argv)

    files: list[Path] = []
    for p in args.paths or [Path(".")]:
        if p.is_dir():
            files += find(p)
        elif p.is_file():
            files.append(p)
        else:
            print(f"check_dockerfile: {p}: no such file or folder", file=sys.stderr)
            return 2
    if not files:
        print(
            "check_dockerfile: no Dockerfile found (Dockerfile, Containerfile, *.Dockerfile)",
            file=sys.stderr,
        )
        return 2

    findings = [f for path in files for f in check(path)]
    failed = any(f.severity == ERROR or args.strict for f in findings)
    if args.json:
        print(
            json.dumps(
                {
                    "files": [str(p) for p in files],
                    "findings": [asdict(f) for f in findings],
                    "ok": not failed,
                },
                indent=2,
            )
        )
    else:
        for f in findings:
            print(f"{f.path}:{f.line}: {f.severity} {f.rule}: {f.message}")
        errors = sum(f.severity == ERROR for f in findings)
        print(
            f"{len(files)} Dockerfile(s), {errors} error(s), {len(findings) - errors} warning(s)",
            file=sys.stderr,
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
