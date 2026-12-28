---
name: stack-cli
description: "Conventions and test workflow for command-line tools, shell scripts, provisioners, infrastructure code and small libraries: safe re-runs, dry runs, exit codes, data on stdout and messages on stderr, quoting, temp files, atomic writes, privileges, secrets, OS and package-manager detection, and testing in a throwaway HOME with stubbed commands. Use when adding or changing a CLI, a shell or Python script, an installer, a systemd unit, a cron job, Ansible, Terraform or a library; and when the user says 'CLI', 'script', 'shell', 'bash', 'installer', 'provision', 'dotfiles', 'systemd' or 'shellcheck'."
---

# CLI tools, scripts and infrastructure

Find the entry points first: `bin/`, `scripts/`, `[project.scripts]`, the `bin` field of
`package.json`, `Makefile`, installers and units. The project's README and code win over this file.

## The rules

| Rule | What it means |
|---|---|
| Safe to run twice | A second run changes nothing and reports that. Check before changing; never append the same line again |
| Show before changing | Anything that changes a machine offers `--dry-run`, which changes nothing. That includes the tool's own state file: a service or loop running dry saves no state, since a decision it records ("done", "seen", "kept") would make the later real run skip that item |
| Never destroy by default | Back up what you replace. Deleting data needs an explicit flag; refuse an empty or root path |
| Data on stdout | Results go to stdout, messages to stderr. With `--json`, stdout is one valid JSON document and nothing else |
| Honest exit codes | `0` worked, non-zero failed, `2` wrong usage. A partial failure is a failure. A pipeline fails when any part fails. A command that fans out to other machines exits non-zero and names the failed targets when any remote run fails, even if a single local run deliberately exits `0` on problems |
| A timeout is not a success | A run that starts a job elsewhere (an import, a build, a migration) and polls it reports "still running" when the wait runs out, and leaves alone whatever the job may still be reading or moving. Falling out of the poll loop must not lead into the success path. Test the loop with a job that never finishes |
| Survive an older copy | When one copy of a tool drives another (over ssh, a queue or a hook), the other may be a version behind and reject a new flag before it can update itself. Pass new options in a form the old version ignores, such as an environment variable (kept across a self-update that re-execs), or check the remote's version first |
| No one's machine in the code | No hardcoded user, home, hostname, IP, repository owner or token. Detect it, or read a flag, environment variable or config |
| Detect the platform | Read `/etc/os-release` and `uname`; check `command -v`. Stop with a clear message on what is not supported |
| Least privilege | Run as the user. Ask for root only for the step that needs it, and write user files as that user |
| Secrets stay out | Not in arguments (`ps` shows them), logs, shell history or the repository. Read them from the environment or a mode-600 file |
| Writes are atomic | Write a temp file in the same folder, then rename. An interrupted run leaves the old file whole |
| Shared folders hold traps | In a folder other users or apps can write (a shared downloads or upload folder, `/tmp`), a fixed file name may already be a symlink to a secret. Never open, read back or overwrite that name: create the file with `mkstemp` in the same folder and rename it over the name, which replaces a symlink instead of following it. Keep the copy you read back in a private folder |
| Clean up only what is empty | Remove what a run left behind with `rmdir`, deepest folder first, which cannot remove a file. Never `rm -rf` or `rmtree` a folder that may hold a person's files, even when every file looks like junk (notes and photos have the same extensions). Move what is left where they will find it |
| Preview flags fail closed | A wrapper that forwards arguments passes `--dry-run` and `--print` to the child unchanged. If it cannot tell that they arrived, it refuses to run. Its argument handling (a filter, an argv offset) is tested before the first real call |
| Develop off the live copy | Never edit or test a tool in the checkout that a live service or timer runs from. Use a worktree |

## Shell

```bash
#!/usr/bin/env bash
set -euo pipefail
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
```

- Quote every expansion: `"$path"`, `"${items[@]}"`. Use `--` before user-supplied paths.
- Guard deletion: `rm -rf "${dir:?}/cache"`.
- Under `set -e`, an assignment takes the exit status of its command substitution, so
  `state="ok$([ "$x" = true ] && echo ', extra')"` ends the script, with no message, when the test is false.
  Give it a fallback (`&& echo ', extra' || true`) or use an `if`. The opposite trap: `local v="$(cmd)"`
  hides a failing `cmd`, so declare with `local v` first, then assign.
- `pgrep -f` and `pkill -f` match against full command lines, including the shell running the
  check: `ssh host 'pgrep -f job-runner.sh'` always finds the remote `bash -c '...'` that holds the
  pattern, so a wait-until-idle loop never ends, and `pkill -f` can kill the checking shell. Use a
  pattern that cannot match itself (`pgrep -f 'job-runne[r].sh'`), or check a PID file or a
  listening port.
- A script fed on standard input (`bash -s < script`, `ssh host 'bash -s' < script`, a heredoc)
  shares that input with every command in it: `ssh`, `adb shell`, `ffmpeg` and others read it and
  swallow the rest of the script, which then ends early, often with status 0. Give each
  `</dev/null` (or `ssh -n`, `ffmpeg -nostdin`), or pass one command string to `ssh -n` instead of
  feeding a script.
- macOS ships BSD tools and an old bash: `sed -i`, `readlink -f`, `date -d` and `grep -P` differ.
  Avoid them in portable scripts, or check the platform first.
- Never pipe a download into a shell without saying so. Download to a file over HTTPS, then run it.

## Config keys

When a script's behaviour moves from hard-coded steps into config keys:

- Declare every key once, as a table in the script (`key|type|default`), with one checker per type
  (bool, integer range, enum, list, path-safe name). A `case` branch per key drifts and lets values
  through unchecked.
- Keep each default equal to the old hard-coded behaviour, so adding a key changes nothing until
  someone sets it.
- Write an empty list as an explicit sentinel (`none`): an empty value is easily read as "use the
  default" on the other side.
- When another program writes that config from a JSON schema (a dashboard, an engine), add a test
  that parses the script's table and requires the same keys and defaults as the schema, so both
  fail together when one changes.
- When the same layering or merge rules are implemented in two languages, add a test that runs both
  on one fixture and compares the results.

## Python and Node tools

- Use the argument parser for `--help` and usage errors. State the minimum runtime and check it at
  start with a one-line message, not a traceback.
- Prefer the standard library in a tool that must run before anything is installed.
- Pass commands as a list, never a shell string built from input.

## Calling other CLIs

- Distribution packages lag upstream: the `gh` in an LTS repository rejects newer `--json` fields
  (`stateReason`, `closingIssuesReferences`) with `Unknown JSON field` and exit 1, and the feature
  that asked for them fails for every user on that version. Treat `Unknown JSON field` as an older
  `gh`: retry without the field and fetch it through `gh api` (REST), which every version supports.
  The same goes for any tool whose output fields grow between versions.
- Report the first meaningful line of a failed command's stderr, not the last: `gh` ends that error
  with an indented list of the fields it knows, so the last line reads `url` and explains nothing.
- Test with a stub of the tool that rejects the newer fields the way the old version does.

## Services an installer sets up

- A systemd user unit runs with a minimal `PATH` that usually lacks `~/.local/bin`: set
  `Environment=PATH=...` in the unit when the service calls tools installed there, or a status page
  silently shows "none found" instead of failing. That line replaces systemd's default `PATH`, so
  write the full standard list after the extra folders (`/usr/local/sbin:/usr/local/bin:/usr/sbin:
  /usr/bin:/sbin:/bin`), or tools in sbin (`iw`, `ip`, `ethtool`) go missing. Build it from one
  shared value for every unit the installer writes, and test the rendered unit.
- A script a service, cron or ssh command may run must not assume an interactive `PATH`: look in
  `/usr/local/sbin`, `/usr/sbin` and `/sbin` too (append them when missing) before reporting a tool
  as not installed.
- User units stop at logout unless lingering is on (`loginctl show-user $USER -p Linger`); check it
  and tell the user the one command that turns it on, rather than running sudo for them.
- A reverse proxy in front of a local service (for example `tailscale serve`) makes every request
  arrive from 127.0.0.1, so "local requests only" checks in that service stop protecting anything.
  Publish only the paths clients need, and never the admin API. Such a proxy also passes bodies
  through uncompressed: a service that serves a web app or large JSON compresses its own responses
  (stack-web has the check).
- An upstream that hashes or rewrites its own config on start (a plaintext key replaced by its hash)
  owns that file afterwards: write it once, never overwrite it on re-install, and keep the plaintext
  value the tool itself needs in a separate mode-600 file.
- A queue an API pops on read (each record handed out once) needs exactly one persistent reader that
  stores what it takes; document it, so nobody drains it by hand while debugging.
- Updating a pinned dependency automatically: back up its state, move, health-check, and move back
  on failure, recording the outcome where the user will see it. Test the rollback for real by moving
  to a version known to fail the check.

## Libraries

Keep the public API small and named. Do not print, exit or change global state from library code.
State the supported runtime versions. A breaking change needs a major version and a changelog line.

## Running unattended

Timers, cron jobs and scripts that reach other hosts over ssh or look up new DNS names fail silently.
Read [the unattended rules](references/unattended.md): a timer needs `OnCalendar=` to keep a next run
(check `systemctl --user list-timers`), ssh connections are reused and backed off on resets, and a new
name is checked against its authoritative server before anyone resolves it through a cache.

## Test it

Run tests against a throwaway `HOME`, with stubs at the front of `PATH` for anything that reaches
the network or changes the system (`git push`, `apt-get`, `systemctl`, `sudo`, `curl`).
A script that reads fixed paths (`/sys`, `/proc`, `/usr/sbin/<tool>`) needs a root-prefix override
(for example `SYSROOT=...`) so tests can point it at fixtures instead.

Stub commands and fixtures print fixed text with `printf '%s\n' '<text>'`, never `echo`. `echo`
expands backslash escapes under dash (the `/bin/sh` on Debian and Ubuntu) and differs again in BusyBox,
so a JSON fixture with `\n` in a string breaks only there. A heredoc that holds `$` or backslashes
quotes its delimiter (`<<'EOF'`).

A wrapper that forwards to a command that changes the system is tested with a stub child that echoes
its argv. Before the wrapper runs for real even once, the stub must show that `--dry-run` and `--print`
arrived, and that a flag the wrapper cannot pass on makes it refuse.

A CLI split into a thin wrapper and an engine often passes only a fixed list of subcommands through.
A subcommand added to the engine goes into that list in the same change, and at least one test runs
the real wrapper (in a throwaway `HOME`, against example config) for every subcommand the docs name;
tests on the engine alone and on the help text pass while the wrapper stops at its usage line. A
test that every subcommand in the wrapper's help line is dispatched catches the rest.

| Case | Must hold |
|---|---|
| Fresh machine | Works with an empty `HOME` and no config |
| Second run | Reports no change, and files are identical |
| `--dry-run` | Changes nothing |
| Path with spaces, odd username | Still works |
| Missing tool, unsupported OS | A clear message and a non-zero exit |
| Failure halfway | Non-zero exit, nothing half-written, and a re-run recovers |
| Every documented subcommand, through the real wrapper | Reaches the engine instead of the usage line |
| `--json` | `json.loads(stdout)` succeeds on every path, including errors and skipped items |
| Minimal `PATH` (`env -i HOME=$HOME PATH=/usr/bin:/bin`) | Same results as from a login shell: the way a service, cron or ssh runs it |
| Remote copy one version behind (a stub that rejects unknown flags, or one target that fails) | The new option still reaches it or is skipped with a message, and the fan-out exits non-zero naming the failed target |

Checks, when the tools are present (say which were not):

```bash
bash -n script.sh
shellcheck script.sh
python3 -m compileall -q scripts
```

**Finish:** a changelog line for the change and the documents it touches (docsync skill:
`check_docs.py --changed`).

**Gate:** the tests and checks must pass before the next kit step. Then `/break` attacks the change
with [the tooling attacks](../harden/references/tooling_attacks.md).
