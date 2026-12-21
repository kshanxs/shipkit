#!/usr/bin/env python3
"""
The facts a catch-up stands on, read live from git and the forge, as JSON. Standard library only. Read-only:
the trial rebase runs in a throwaway worktree that is removed before the script exits.

    python3 ketchup.py gather [--base origin/main] [--trial] [--no-fetch] [--handoff-rows 3]

`gather` prints one JSON object:

    repo      root, branch, head, base (the default branch's remote ref)
    branch    ahead/behind the base, whether every commit is already in the base (patch-equivalent),
              the upstream and whether it is pushed, and the uncommitted paths (left untouched)
    overlap   paths this branch changes that the base also changed since they split: where a clean
              rebase can still be wrong in meaning
    prs       the branch's pull requests (state, draft, review, checks) through `gh`, or null with a reason
    trial     with --trial: "clean", "conflict" with the files, or "skipped" with a reason
    handoff   the newest Work log rows of HANDOFF.md, when the project has one
    signals   short facts for the verdict, such as "pr-merged" or "already-in-base"

Exit 0 on success, 2 when this is not a git repository.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def git(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()


def lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line]


def default_base(root: Path) -> str:
    """origin/HEAD when the clone recorded it, else origin/main or origin/master, else local main or master."""
    ref = git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", cwd=root, check=False)
    if ref:
        return ref
    for name in ("origin/main", "origin/master", "main", "master"):
        if git("rev-parse", "--verify", "--quiet", name, cwd=root, check=False):
            return name
    raise RuntimeError("no default branch found; pass --base")


def branch_state(root: Path, base: str) -> dict:
    behind, ahead = (int(n) for n in git("rev-list", "--left-right", "--count", f"{base}...HEAD", cwd=root).split())
    # `git cherry` marks with "-" each commit whose change is already in the base (squash or rebase merges).
    cherry = lines(git("cherry", base, "HEAD", cwd=root, check=False))
    upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}", cwd=root, check=False) or None
    unpushed = int(git("rev-list", "--count", f"{upstream}..HEAD", cwd=root)) if upstream else None
    dirty = [line[3:] for line in git("status", "--porcelain", cwd=root).splitlines() if line]
    return {
        "ahead": ahead,
        "behind": behind,
        "already_in_base": bool(cherry) and all(line.startswith("-") for line in cherry),
        "upstream": upstream,
        "unpushed": unpushed,
        "dirty": dirty,
    }


def overlap(root: Path, base: str) -> list[str]:
    fork = git("merge-base", base, "HEAD", cwd=root)
    ours = set(lines(git("diff", "--name-only", fork, "HEAD", cwd=root)))
    theirs = set(lines(git("diff", "--name-only", fork, base, cwd=root)))
    return sorted(ours & theirs)


def pull_requests(root: Path, branch: str) -> tuple[list[dict] | None, str | None]:
    if not shutil.which("gh"):
        return None, "gh is not installed"
    fields = "number,title,state,isDraft,url,author,reviewDecision,statusCheckRollup,mergedAt"
    result = subprocess.run(
        ["gh", "pr", "list", "--head", branch, "--state", "all", "--json", fields],
        cwd=root, capture_output=True, text=True,
    )  # fmt: skip
    if result.returncode != 0:
        first = next(iter(lines(result.stderr)), "gh pr list failed")
        return None, first
    out = []
    for pr in json.loads(result.stdout or "[]"):
        checks = {"pass": 0, "fail": 0, "pending": 0}
        for check in pr.get("statusCheckRollup") or []:
            verdict = (check.get("conclusion") or check.get("state") or "").upper()
            if verdict in ("SUCCESS", "NEUTRAL", "SKIPPED"):
                checks["pass"] += 1
            elif verdict in ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"):
                checks["fail"] += 1
            else:
                checks["pending"] += 1
        out.append({
            "number": pr["number"],
            "title": pr["title"],
            "state": pr["state"],
            "draft": pr.get("isDraft", False),
            "url": pr["url"],
            "author": (pr.get("author") or {}).get("login"),
            "review": pr.get("reviewDecision") or None,
            "checks": checks,
        })  # fmt: skip
    return out, None


def trial_rebase(root: Path, base: str) -> dict:
    """Rebase a detached copy of HEAD onto the base in a throwaway worktree; the real branch never moves."""
    folder = Path(tempfile.mkdtemp(prefix="ketchup-trial-"))
    target = folder / "tree"
    try:
        git("worktree", "add", "--quiet", "--detach", str(target), "HEAD", cwd=root)
        result = subprocess.run(["git", "rebase", "--quiet", base], cwd=target, capture_output=True, text=True)
        if result.returncode == 0:
            return {"result": "clean"}
        conflicts = lines(git("diff", "--name-only", "--diff-filter=U", cwd=target, check=False))
        git("rebase", "--abort", cwd=target, check=False)
        return {"result": "conflict", "files": conflicts}
    finally:
        git("worktree", "remove", "--force", str(target), cwd=root, check=False)
        shutil.rmtree(folder, ignore_errors=True)
        git("worktree", "prune", cwd=root, check=False)


def handoff_rows(root: Path, count: int) -> dict | None:
    path = root / "HANDOFF.md"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    section = re.split(r"^## Work log\s*$", text, maxsplit=1, flags=re.M)
    rows = []
    if len(section) == 2:
        for line in section[1].splitlines():
            if line.startswith("## "):
                break
            if line.startswith("|") and not re.match(r"^\|\s*(Date|-+)", line):
                rows.append(line.strip())
    return {"file": "HANDOFF.md", "rows": rows[:count]}


def signals(branch: dict, prs: list[dict] | None, trial: dict | None) -> list[str]:
    out = []
    for pr in prs or []:
        if pr["state"] == "MERGED":
            out.append(f"pr-merged #{pr['number']}")
        elif pr["state"] == "CLOSED":
            out.append(f"pr-closed #{pr['number']}")
        elif pr["checks"]["fail"]:
            out.append(f"checks-failing #{pr['number']}")
    if branch["ahead"] == 0:
        out.append("no-commits-ahead")
    elif branch["already_in_base"]:
        out.append("already-in-base")
    if branch["unpushed"]:
        out.append("unpushed-commits")
    if branch["dirty"]:
        out.append("uncommitted-changes")
    if trial and trial["result"] == "conflict":
        out.append("rebase-conflicts")
    return out


def gather(args: argparse.Namespace) -> dict:
    root = Path(git("rev-parse", "--show-toplevel"))
    if not args.no_fetch and git("remote", cwd=root, check=False):
        subprocess.run(["git", "fetch", "--quiet", "--prune"], cwd=root, capture_output=True, text=True)
    base = args.base or default_base(root)
    name = git("branch", "--show-current", cwd=root) or None
    branch = branch_state(root, base)
    prs, prs_note = pull_requests(root, name) if name else (None, "detached HEAD")
    if not args.trial:
        trial = None
    elif branch["behind"] == 0:
        trial = {"result": "skipped", "reason": "already on the latest base"}
    else:
        trial = trial_rebase(root, base)
    return {
        "repo": {"root": str(root), "branch": name, "head": git("rev-parse", "HEAD", cwd=root), "base": base},
        "branch": branch,
        "overlap": overlap(root, base),
        "prs": prs,
        "prs_note": prs_note,
        "trial": trial,
        "handoff": handoff_rows(root, args.handoff_rows),
        "signals": signals(branch, prs, trial),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("gather", help="print the catch-up facts as JSON")
    g.add_argument("--base", help="the ref to compare against (default: the remote's default branch)")
    g.add_argument("--trial", action="store_true", help="try the rebase in a throwaway worktree")
    g.add_argument("--no-fetch", action="store_true", help="do not fetch first")
    g.add_argument("--handoff-rows", type=int, default=3)
    args = parser.parse_args(argv)
    if subprocess.run(["git", "rev-parse", "--git-dir"], capture_output=True).returncode != 0:
        print("ketchup: not a git repository", file=sys.stderr)
        return 2
    try:
        print(json.dumps(gather(args), indent=2))
    except RuntimeError as error:
        print(f"ketchup: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
