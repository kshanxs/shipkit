#!/usr/bin/env python3
"""
check_typecheck.py: a `tsc` script that checks no files and passes. Standard library only.

    python3 check_typecheck.py [APP_DIR ...]      # default: this folder

A "solution" tsconfig holds `"files": []` and `references`. `tsc --noEmit` (with or without `-p .`)
reads it, checks none of the referenced projects and exits 0. Every `tsc` and `vue-tsc` command in
each folder's package.json scripts is held against the config it reads. CI steps, Makefiles and
other places that call tsc are not read.

Exit 1 when a command checks nothing, 2 when a package.json or tsconfig cannot be read.
"""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

COMPILERS = {"tsc", "vue-tsc"}
STRING_OR_COMMENT = re.compile(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', re.S)
STRING_OR_TRAILING_COMMA = re.compile(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])')


def load_jsonc(path: Path) -> dict:
    """tsconfig allows comments and trailing commas; strings such as "src/**/*" stay as they are."""
    text = STRING_OR_COMMENT.sub(lambda m: m.group(1) or "", path.read_text(encoding="utf-8-sig"))
    return json.loads(STRING_OR_TRAILING_COMMA.sub(lambda m: m.group(1) or "", text))


def inputs(path: Path, depth: int = 0) -> dict:
    """`files` and `include` as tsc sees them: the config's own over what a relative `extends` gives."""
    config = load_jsonc(path)
    merged: dict = {}
    bases = config.get("extends") or []
    for base in [bases] if isinstance(bases, str) else bases:
        if base.startswith(".") and depth < 10:
            target = path.parent / base
            if not target.is_file():
                target = target.with_name(target.name + ".json")
            merged.update(inputs(target, depth + 1))
    merged.update({key: config[key] for key in ("files", "include") if key in config})
    return merged


def checks_nothing(path: Path) -> bool:
    if not load_jsonc(path).get("references"):
        return False
    seen = inputs(path)
    return seen.get("files") == [] and not seen.get("include")


def configs_read(script: str, folder: Path):
    """(command, tsconfig) for each tsc call in one script that does not build the references."""
    lexer = shlex.shlex(script, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    command: list[str] = []
    for token in [*lexer, ";"]:
        if token and set(token) <= set(";&|()"):
            if command[:1] == ["cd"] and len(command) > 1:
                folder = folder / command[1]
            for at, word in enumerate(command):
                if Path(word).name in COMPILERS:
                    config = config_of(command[at + 1 :], folder)
                    if config:
                        yield shlex.join(command), config
                    break
            command = []
        else:
            command.append(token)


def config_of(args: list[str], folder: Path) -> Path | None:
    """The tsconfig these arguments make tsc check, or None when it checks something else."""
    if any(a in ("-b", "--build", "--init", "--version", "-v", "--help", "-h", "--showConfig") for a in args):
        return None
    project = None
    for at, arg in enumerate(args):
        if arg in ("-p", "--project") and at + 1 < len(args):
            project = folder / args[at + 1]
    if project is None:
        if any(a.endswith((".ts", ".tsx", ".vue")) for a in args):
            return None
        project = folder
    return project / "tsconfig.json" if project.is_dir() else project


def main(argv: list[str] | None = None) -> int:
    folders = [Path(a) for a in (sys.argv[1:] if argv is None else argv)] or [Path(".")]
    found = unread = 0
    for folder in folders:
        try:
            scripts = json.loads((folder / "package.json").read_text(encoding="utf-8")).get("scripts", {})
        except (OSError, ValueError) as error:
            print(f"check_typecheck: cannot read {folder / 'package.json'}: {error}")
            unread += 1
            continue
        for name, script in scripts.items():
            try:
                for command, config in configs_read(script, folder):
                    if config.is_file() and checks_nothing(config):
                        found += 1
                        print(f'{folder / "package.json"}: "{name}": `{command}` checks no files: {config} has '
                              '"files": [] and only references. Use `tsc -b`, or `-p` with a config that includes files.')
            except (OSError, ValueError) as error:
                print(f'check_typecheck: cannot check "{name}" in {folder / "package.json"}: {error}')
                unread += 1
    if not found and not unread:
        print("check_typecheck: no script that checks nothing")
    return 1 if found else 2 if unread else 0


if __name__ == "__main__":
    sys.exit(main())
