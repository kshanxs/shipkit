#!/usr/bin/env python3
"""Find what fills a developer machine's disk, prove what is safe to delete, and clear package caches.
Standard library only, Python 3.9 or later, macOS and Linux. One file, so it also runs over SSH:

    ssh <host> python3 - scan < clean_slate.py

    clean_slate.py scan [--projects DIR]... [--name WORD]... [--json]   sizes, read-only
    clean_slate.py check PATH... [--json]                               is each folder safe to delete? read-only
    clean_slate.py clear CACHE... [--projects DIR]... [--yes]           clear named caches; a dry run without --yes

`check` never changes the repository: it asks each remote for its branches as they are now.
`clear` takes only the names `scan` prints. It never touches Docker volumes or containers.
Exit 0 when all is clear, 1 when something is held back or failed, 2 for bad input.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home()
MAC = sys.platform == "darwin"
GIB = 1024**3
DU_SECONDS = 50
LINK_SECONDS = 40
PROJECT_ROOTS = ("Developer", "Projects", "projects", "Code", "code", "src", "dev", "work", "repos", "workspace")
# Ignored files under these are made by a build or an install, so losing them costs only time.
BUILT = re.compile(
    r"(^|/)(node_modules|target|dist|build|out|coverage|\.venv|venv|__pycache__|\.next|\.nuxt|\.turbo|\.vite|\.expo|\.gradle"
    r"|\.dart_tool|\.husky/_|\.vite-hooks/_|Pods|DerivedData|\.pytest_cache|\.ruff_cache|\.mypy_cache|\.tox)(/|$)|\.pyc$|\.tsbuildinfo$|(^|/)\.DS_Store$"
)
# Matched from the start of the command, so a shell or an editor that only mentions the tool does not count.
TOOL = r"^(\S*/)?((node|python[\d.]*|ruby)\s+)?(\S*/)?{0}(\.c?js|\.rb)?\s+"
INSTALL = TOOL + r"(\S+\s+)*(i|install|ci|add|update|upgrade|dlx|exec|x|sync|run|build|fetch)\b"
# name: (paths under home, what coming back costs, a running command that is using it)
CACHES = {
    "pnpm": (["Library/pnpm/store", "Library/Caches/pnpm", ".local/share/pnpm/store", ".cache/pnpm"], "downloads again at the next install", INSTALL.format("pnpm")),
    "npm": ([".npm/_cacache"], "downloads again at the next install", INSTALL.format("npm")),
    "npx": ([".npm/_npx"], "npx tools download again on first use", TOOL.format("npx")),
    "bun": ([".bun/install/cache"], "downloads again at the next install", INSTALL.format("bun")),
    "yarn": (["Library/Caches/Yarn", ".cache/yarn", ".yarn/berry/cache"], "downloads again at the next install", INSTALL.format("yarn")),
    "uv": (["Library/Caches/uv", ".cache/uv"], "downloads again at the next sync", INSTALL.format("uv")),
    "pip": (["Library/Caches/pip", ".cache/pip"], "downloads again at the next install", INSTALL.format("pip3?")),
    "gradle": ([".gradle/caches", ".gradle/wrapper/dists"], "the next Android or JVM build is slow", r"^\S*java\s.*Gradle(Daemon|WrapperMain)|^(\S*sh\s+)?\S*gradlew?\s"),
    "cargo": ([".cargo/registry/cache", ".cargo/registry/src", ".cargo/git/checkouts"], "crates download again", INSTALL.format("cargo")),
    "go": (["Library/Caches/go-build", ".cache/go-build"], "the next Go build is slow", TOOL.format("go") + r"(build|test|run|install)\b"),
    "homebrew": (["Library/Caches/Homebrew", ".cache/Homebrew"], "bottles download again", TOOL.format("brew")),
    "cocoapods": (["Library/Caches/CocoaPods"], "pods download again", TOOL.format("pod")),
    "xcode": (["Library/Developer/Xcode/DerivedData"], "the next Xcode build is slow", r"^\S*(xcodebuild\b|Xcode\.app/Contents/MacOS/Xcode)"),
}  # fmt: skip
PRIVATE = ("Desktop", "Documents", "Downloads", "Movies", "Music", "Pictures", ".Trash")
DOCKER = {"docker-images": "Images", "docker-build-cache": "Build Cache"}


def run(*command: str, seconds: float = 30, cwd: Path | None = None) -> tuple[int, str]:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes -o ConnectTimeout=10")
    try:
        done = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=seconds, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return 124, ""
    return done.returncode, done.stdout.decode("utf-8", "replace")


def real(path: Path | str) -> str:
    return os.path.realpath(os.path.expanduser(str(path)))


def inside(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def free() -> int:
    return shutil.disk_usage(HOME).free


def size(path: Path) -> int | None:
    """Bytes on disk, without crossing into another disk. None when it took too long, -1 when it may not be read."""
    code, out = run("du", "-xsk", str(path), seconds=DU_SECONDS)
    head = out.split(None, 1)
    if code == 124:
        return None
    return int(head[0]) * 1024 if head and head[0].isdigit() else -1


def human(count: int | None) -> str:
    if count is None:
        return "too slow"
    return f"{count / GIB:.1f} GB" if count >= GIB / 10 else f"{count / 1024**2:.0f} MB"


def sizes(paths: list[Path]) -> dict[Path, int | None]:
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(paths, pool.map(size, paths)))


def cache_paths(name: str) -> list[Path]:
    return [HOME / p for p in CACHES[name][0] if (HOME / p).is_dir()]


def roots(given: list[str]) -> list[Path]:
    if given:
        return [Path(real(p)) for p in given]
    found: dict[tuple[int, int], Path] = {}
    for name in PROJECT_ROOTS:  # a case-insensitive disk shows Code and code as one folder
        if (HOME / name).is_dir():
            info = (HOME / name).stat()
            found.setdefault((info.st_dev, info.st_ino), HOME / name)
    return list(found.values())


# ── Who is using it ───────────────────────────────────────────────────────────


def processes() -> list[tuple[int, str]]:
    """Every process but this one and the shells that started it, whose command lines name the path too."""
    rows, parent = {}, {}
    for line in run("ps", "-axwwo", "pid=,ppid=,command=")[1].splitlines():
        bits = line.split(None, 2)
        if len(bits) == 3:
            rows[int(bits[0])], parent[int(bits[0])] = bits[2], int(bits[1])
    mine = os.getpid()
    while mine in rows:
        del rows[mine]
        mine = parent.get(mine, 0)
    return list(rows.items())


def open_files() -> list[tuple[int, str]] | None:
    """(pid, path) for the files and working folders this user can see. None when that cannot be read."""
    found: list[tuple[int, str]] = []
    if Path("/proc/self/fd").exists():
        for proc in Path("/proc").iterdir():
            if not proc.name.isdigit():
                continue
            links = [proc / "cwd", proc / "exe"]
            try:
                links += list((proc / "fd").iterdir())
            except OSError:
                pass
            for link in links:
                try:
                    found.append((int(proc.name), os.readlink(link)))
                except OSError:
                    pass
        return found
    code, out = run("lsof", "-nPw", "-u", str(os.getuid()), "-F", "pn", seconds=45)
    if not out:
        return None
    pid = 0
    for line in out.splitlines():
        if line[:1] == "p":
            pid = int(line[1:])
        elif line[:2] == "n/":
            found.append((pid, line[1:]))
    return found


class Users:
    """One look at processes, services and containers, asked about many paths."""

    def __init__(self) -> None:
        self.processes = processes()
        self.files = open_files()
        self.services = self._services()
        self.mounts = self._mounts()

    def _services(self) -> list[tuple[str, str]]:
        found = []
        for folder in (HOME / "Library/LaunchAgents", Path("/Library/LaunchAgents"), Path("/Library/LaunchDaemons")):
            for file in folder.glob("*.plist"):
                try:
                    found.append((file.name, plistlib.dumps(plistlib.loads(file.read_bytes())).decode()))
                except Exception:  # an unreadable or broken plist says nothing about the path
                    continue
        for folder in (HOME / ".config/systemd/user", Path("/etc/systemd/system")):
            for file in [*folder.glob("*.service"), *folder.glob("*.timer")]:
                try:
                    found.append((file.name, file.read_text(errors="replace").replace("%h", str(HOME))))
                except OSError:
                    continue
        found.append(("crontab", run("crontab", "-l", seconds=5)[1].replace("$HOME", str(HOME)).replace("~/", f"{HOME}/")))
        return found

    def _mounts(self) -> list[tuple[str, str]]:
        ids = run("docker", "ps", "-aq", seconds=10)[1].split()
        if not ids:
            return []
        try:
            boxes = json.loads(run("docker", "inspect", *ids, seconds=15)[1] or "[]")
        except ValueError:
            return []
        return [(box["Name"].lstrip("/"), m["Source"]) for box in boxes for m in box.get("Mounts", []) if m.get("Type") == "bind"]

    def of(self, path: Path) -> list[str]:
        names = {str(path).rstrip("/"), real(path)}
        if MAC:
            names |= {n[len("/private") :] for n in names if n.startswith("/private/")}
        pattern = re.compile("(?:%s)(?![\\w.-])" % "|".join(re.escape(n) for n in names))
        commands = dict(self.processes)
        pids = {pid for pid, command in self.processes if pattern.search(command)}
        pids |= {pid for pid, file in self.files or [] if pid in commands and any(inside(file, n) for n in names)}
        why = [f"in use by process {pid}: {commands[pid][:90]}" for pid in sorted(pids)[:5]]
        if self.files is None:
            why.append("could not list open files, so it may be in use")
        why += [f"started from here by {name}" for name, text in self.services if pattern.search(text)]
        why += [f"mounted by the container {name}" for name, source in sorted(set(self.mounts)) if any(inside(source, n) for n in names)]
        return why


# ── Is there another copy ─────────────────────────────────────────────────────


def lines(text: str, limit: int = 5) -> str:
    rows = [r.strip() for r in text.splitlines() if r.strip()]
    return "; ".join(rows[:limit]) + (f"; and {len(rows) - limit} more" if len(rows) > limit else "")


def nested(path: Path) -> list[Path]:
    found = []
    for folder, names, files in os.walk(path):
        here = Path(folder)
        if here != path and (".git" in names or ".git" in files):
            found.append(here)
        names[:] = [n for n in names if n not in (".git", "node_modules", "target", ".venv", "Pods")]
    return found


def copies(path: Path) -> list[str]:
    """Why a Git folder still holds something that exists nowhere else."""

    def git(*args: str, seconds: float = 30) -> tuple[int, str]:
        return run("git", "-C", str(path), *args, seconds=seconds)

    code, top = git("rev-parse", "--show-toplevel")
    if code or real(top.strip()) != real(path):
        return ["not the top of a Git repository, so nothing proves another copy exists"]
    why = []
    code, changed = git("-c", "core.quotePath=false", "status", "--porcelain")
    if code:
        why.append("git status failed")
    if changed.strip():
        why.append(f"{len(changed.splitlines())} uncommitted: {lines(changed)}")
    # Git lists a nested repository as one folder; check() looks inside those by itself.
    ignored = "\n".join(f for f in git("-c", "core.quotePath=false", "ls-files", "-oi", "--exclude-standard")[1].splitlines()
                        if not BUILT.search(f) and not (path / f / ".git").exists())
    if ignored:
        why.append(f"{len(ignored.splitlines())} ignored files that no build makes: {lines(ignored)}")

    linked = (path / ".git").is_file()  # a linked worktree or a submodule: branches and stashes live in the main checkout
    if not linked:
        stashes = git("stash", "list")[1]
        if stashes.strip():
            why.append(f"{len(stashes.splitlines())} stashed: {lines(stashes)}")
        others = [w[9:] for w in git("worktree", "list", "--porcelain")[1].splitlines() if w.startswith("worktree ") and real(w[9:]) != real(path)]
        if others:
            why.append(f"{len(others)} linked worktrees stop working without it: {lines(chr(10).join(others))}")

    remotes = git("remote")[1].split()
    if not remotes:
        return [*why, "no remote"]
    # Ask the remotes now: the saved origin/* refs may name a branch that was since deleted or rewritten.
    live, silent = set(), []
    with ThreadPoolExecutor(4) as pool:
        for name, (code, out) in zip(remotes, pool.map(lambda r: git("ls-remote", "--heads", "--tags", r, seconds=40), remotes)):
            live |= {row.split()[0] for row in out.splitlines() if row.strip()}
            silent += [name] if code else []
    if silent:
        why.append(f"could not reach the remote {', '.join(silent)}")
    known = [sha for sha in live if re.fullmatch(r"[0-9a-f]{40,64}", sha)]
    have = subprocess.run(["git", "-C", str(path), "cat-file", "--batch-check"], input="\n".join(known).encode(), capture_output=True)
    here = [row.split()[0] for row in have.stdout.decode().splitlines() if not row.endswith("missing")]
    refs = ["HEAD"] if linked else ["HEAD", "--branches", "--tags"]
    command = ["git", "-C", str(path), "log", "--format=%h %s", *refs, "--stdin"]
    log = subprocess.run(command, input="".join(f"^{sha}\n" for sha in here).encode(), capture_output=True)
    missing = log.stdout.decode("utf-8", "replace")
    if log.returncode:
        why.append("could not compare the commits with the remote")
    elif missing.strip():
        why.append(f"{len(missing.splitlines())} commits on no remote (fetch first if the remote moved): {lines(missing)}")
    return why


def check(path: Path, users: Users) -> dict:
    if path.is_symlink():
        return {"path": str(path), "clear": False, "why": [f"a link to {os.readlink(path)}: check that folder instead"]}
    if not path.is_dir():
        return {"path": str(path), "clear": False, "why": ["not a folder"]}
    if real(path) in (real(HOME), "/") or inside(real(HOME), real(path)):
        return {"path": str(path), "clear": False, "why": ["holds the home folder"]}
    why = users.of(path) + copies(path)
    for repo in nested(path):
        why += [f"nested repository {repo.relative_to(path)}: {reason}" for reason in copies(repo)]
    return {"path": str(path), "clear": not why, "why": why}


# ── Caches ────────────────────────────────────────────────────────────────────


def links_into(caches: list[Path], folders: list[Path]) -> tuple[list[str], bool]:
    """Links in projects and installed tools that lead into a cache, and whether every folder was read in time."""
    targets, found, end = [real(c) for c in caches], [], time.monotonic() + LINK_SECONDS
    tools = [HOME / p for p in ("Library/pnpm", ".local/share/pnpm", ".local/bin", ".bun/install/global", ".bun/bin", ".npm-global", ".local/share/uv/tools")]
    todo = [(str(f), 0) for f in [*tools, *folders] if f.is_dir()]
    while todo:
        if time.monotonic() > end:
            return found, False
        folder, depth = todo.pop()
        if any(inside(folder, t) for t in targets):
            continue
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        packages = os.path.basename(folder) == "node_modules" or os.path.basename(folder).startswith("@")
        for entry in entries:
            if entry.is_symlink():
                if any(inside(real(entry.path), t) for t in targets):
                    found.append(entry.path)
            elif entry.is_dir(follow_symlinks=False) and depth < 7 and entry.name not in (".git", "target", ".pnpm", "Pods"):
                if not packages or entry.name.startswith("@"):
                    todo.append((entry.path, depth + 1))
    return found, True


def docker_usage() -> dict[str, dict]:
    rows = {}
    for row in run("docker", "system", "df", "--format", "{{json .}}", seconds=40)[1].splitlines():
        try:
            data = json.loads(row)
        except ValueError:
            continue
        rows[data.get("Type", "")] = data
    return rows


def erase(path: Path) -> None:
    def unlock(function, target, _info) -> None:  # some caches store read-only folders
        try:
            os.chmod(os.path.dirname(target), stat.S_IRWXU)
            if not os.path.islink(target):
                os.chmod(target, stat.S_IRWXU)
            function(target)
        except OSError:
            pass  # clear() reports what is left

    shutil.rmtree(path, onerror=unlock)


def clear(names: list[str], projects: list[str], yes: bool) -> int:
    unknown = [n for n in names if n not in CACHES and n not in DOCKER]
    if unknown:
        print(f"unknown cache: {', '.join(unknown)}. Known: {', '.join([*CACHES, *DOCKER])}", file=sys.stderr)
        return 2
    names = list(dict.fromkeys(names))
    users, held, start = Users(), 0, free()
    print(f"{platform.node()}: {human(start)} free")
    for name in names:
        if name in DOCKER:
            usage = docker_usage().get(DOCKER[name])
            if not usage:
                print(f"HOLD   {name}: Docker does not answer")
                held += 1
                continue
            if not yes:
                print(f"would clear {name}: up to {usage['Reclaimable']}")
                continue
            if name == "docker-images":
                code, out = run("docker", "image", "prune", "-af", seconds=600)
            else:
                # The default builder can belong to another app that is not running. A context's own builder has its name.
                context = run("docker", "context", "show", seconds=10)[1].strip() or "default"
                code, out = run("docker", "buildx", "prune", "--builder", context, "-af", seconds=600)
            print(f"{'cleared' if not code else 'FAILED'} {name}: {lines(out.splitlines()[-1] if out.strip() else '')}")
            held += bool(code)
            continue
        paths = cache_paths(name)
        if not paths:
            print(f"nothing to clear for {name}")
            continue
        why = [f"running now: {command[:90]}" for _, command in users.processes if re.search(CACHES[name][2], command)]
        why += [reason for path in paths for reason in users.of(path)]
        why += [f"{path} is a link" for path in paths if path.is_symlink()]
        linked, complete = links_into(paths, roots(projects))
        if linked:
            why.append(f"{len(linked)} installed links lead into it and would break: {lines(chr(10).join(linked), 3)}")
        if why:
            held += 1
            print(f"HOLD   {name}: " + "\n         ".join(why))
            continue
        if not complete:
            print(f"note   {name}: not every project was searched for links into it; reinstall one that breaks")
        if not yes:
            print(f"would clear {name}: {', '.join(f'{p} ({human(s)})' for p, s in sizes(paths).items())}; {CACHES[name][1]}")
            continue
        for path in paths:
            erase(path)
        left = [p for p in paths if p.exists()]
        print(f"FAILED {name}: still there: {', '.join(map(str, left))}" if left else f"cleared {name}")
        held += bool(left)
    if yes:
        print(f"{platform.node()}: {human(free())} free, {human(max(0, free() - start))} more than before")
    else:
        print("Dry run. Nothing was deleted. Add --yes once the user has agreed.")
    return 1 if held else 0


# ── Scan ──────────────────────────────────────────────────────────────────────


def named(words: list[str]) -> list[Path]:
    """Folders that carry a project's name outside the projects folder: worktrees, builds, temp files."""
    found, tops = [], [HOME / ".cache", HOME / "Library/Caches", HOME, Path("/tmp"), Path("/var/tmp")]
    seen: set[str] = set()
    skip = {"node_modules", ".git", "Library", ".Trash", "Pictures", "Music", "Movies"}
    todo = [(t, 0) for t in tops if t.is_dir()]
    while todo:
        folder, depth = todo.pop()
        if real(folder) in seen:
            continue
        seen.add(real(folder))
        try:
            entries = [e for e in os.scandir(folder) if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        for entry in entries:
            if any(w.lower() in entry.name.lower() for w in words):
                found.append(Path(entry.path))
            elif depth < 3 and entry.name not in skip:
                todo.append((Path(entry.path), depth + 1))
    return found


def scan(projects: list[str], words: list[str]) -> dict:
    folders = roots(projects)
    caches = {n: cache_paths(n) for n in CACHES}
    children = [c for r in folders for c in r.iterdir() if c.is_dir() and not c.is_symlink()]
    top = [c for c in HOME.iterdir() if c.name not in ("Library", ".cache", ".local") and c not in folders]
    for wide in (".cache", ".local/share", *(("Library/Application Support", "Library/Caches") if MAC else ())):
        top += (HOME / wide).iterdir() if (HOME / wide).is_dir() else []
    if MAC:
        # macOS asks the user before anything reads these, and the scan would wait for the answer. Other
        # apps' containers are private too: Docker's disk is the one a developer needs.
        top = [t for t in top if t.parent != HOME or t.name not in PRIVATE]
        top += [HOME / "Library" / n for n in ("Developer", "Android", "pnpm", "Containers/com.docker.docker")]
    top = [t for t in top if t.is_dir() and not t.is_symlink()]
    found = named(words) if words else []
    known = sizes(list(dict.fromkeys([*(p for ps in caches.values() for p in ps), *children, *top, *found])))

    def biggest(paths: list[Path], limit: int) -> list[dict]:
        rows = sorted(paths, key=lambda p: -(known[p] if known[p] is not None else 1 << 60))
        return [{"path": str(p), "bytes": known[p]} for p in rows if known[p] is None or known[p] >= 50 * 1024**2][:limit]

    total = shutil.disk_usage(HOME)
    return {
        "machine": platform.node(),
        "system": platform.system(),
        "total": total.total,
        "free": total.free,
        "caches": [{"name": n, "bytes": sum(max(0, known[p] or 0) for p in ps), "partial": any(known[p] is None for p in ps), "cost": CACHES[n][1]} for n, ps in caches.items() if ps],
        "docker": [{"type": t, "size": r.get("Size"), "reclaimable": r.get("Reclaimable")} for t, r in docker_usage().items()],
        "projects": biggest(children, 20),
        "home": biggest(top, 25),
        "named": biggest(found, 40),
        "unreadable": sorted(str(p) for p, s in known.items() if s == -1),
        "skipped": [n for n in PRIVATE if MAC and (HOME / n).is_dir()],
    }


def show(data: dict) -> None:
    print(f"{data['machine']} ({data['system']}): {human(data['free'])} free of {human(data['total'])}\n")
    print("Caches (clean_slate.py clear <name>)")
    for row in sorted(data["caches"], key=lambda r: -r["bytes"]):
        print(f"  {human(row['bytes']):>9}{'+' if row['partial'] else ' '} {row['name']}: {row['cost']}")
    if data["docker"]:
        print("\nDocker (clear docker-images, docker-build-cache; volumes hold data and are never cleared)")
        for row in data["docker"]:
            print(f"  {row['size'] or '':>9}  {row['type']}, {row['reclaimable']} unused")
    for key, title in (("projects", "Projects"), ("home", "Rest of the home folder (includes the caches above)"), ("named", "Folders with that name")):
        if data[key]:
            print(f"\n{title}")
            for row in data[key]:
                print(f"  {human(row['bytes']):>9}  {row['path']}")
    if data["unreadable"]:
        print(f"\n{len(data['unreadable'])} folders could not be read, so their size is unknown (--json lists them)")
    if data["skipped"]:
        print(f"\nNot read, because macOS asks the user first: {', '.join(data['skipped'])}")


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("scan", "check", "clear"):
        sub = commands.add_parser(name)
        if name != "check":
            sub.add_argument("--projects", action="append", default=[], metavar="DIR", help="a folder that holds projects; repeatable")
        if name != "clear":
            sub.add_argument("--json", action="store_true")
    commands.choices["scan"].add_argument("--name", action="append", default=[], metavar="WORD", help="also find folders with this in their name")
    commands.choices["check"].add_argument("paths", nargs="+")
    commands.choices["clear"].add_argument("caches", nargs="+")
    commands.choices["clear"].add_argument("--yes", action="store_true", help="delete; without it nothing is deleted")
    args = parser.parse_args()
    if args.command != "check" and (bad := [p for p in args.projects if not Path(real(p)).is_dir()]):
        print(f"not a folder: {', '.join(bad)}", file=sys.stderr)
        return 2
    if args.command == "clear":
        return clear(args.caches, args.projects, args.yes)
    if args.command == "scan":
        data = scan(args.projects, args.name)
        print(json.dumps(data, indent=2)) if args.json else show(data)
        return 0
    users = Users()
    results = [check(Path(os.path.abspath(os.path.expanduser(p))), users) for p in args.paths]
    if args.json:
        print(json.dumps({"machine": platform.node(), "results": results}, indent=2))
    else:
        print(platform.node())
        for row in results:
            print(f"{'CLEAR' if row['clear'] else 'HOLD '}  {row['path']}" + "".join(f"\n         {w}" for w in row["why"]))
    return 0 if all(r["clear"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
