---
name: clean-slate
description: "Frees disk space on a developer's machine without losing work: finds what fills the disk (projects, worktrees, package caches, Docker, build output, temp files), proves that each folder has another copy and that nothing runs from it, uploads what exists nowhere else, and deletes only what the user agreed to. Works on the machine it runs on and on others over SSH, macOS and Linux. Use when the user says '/clean', 'clean slate protocol', 'free up space', 'disk is full', 'no space left on device', 'what is taking so much space', 'clear the caches', 'clean up Docker', or wants a local project copy removed."
---

# Clean Slate

Delete only what can come back: a cache that downloads again, a build that can be redone, or work
proven to be on a remote. Everything else is kept, uploaded first, or asked about.

```bash
S="$SK/clean-slate/scripts/clean_slate.py"     # $SK: the skills folder this skill is installed in
```

`scan` and `check` only read. `clear` is a dry run until you add `--yes`.

## 1. Pick the machine

A thread often runs on a server while the full disk is the user's laptop. A result speaks only for the
machine named on its first line, so name that machine in every report.

- **"My Mac", "this laptop", a host name:** that machine. If the user named none and several are
  known, scan each one you can reach and show free space per machine. Scanning is read-only.
- **Another machine over SSH:** the script is one file and needs only Python 3.9, not this skill:

  ```bash
  ssh -o BatchMode=yes <host> python3 - scan < "$S"
  ssh -o BatchMode=yes <host> python3 - check /srv/app < "$S"
  ```

- **No SSH to it, but T3 Code is linked to it:** run it there through T3, with a child task whose
  `target.environmentId` is that machine's.
- **Asleep or unreachable:** say so and stop for that machine. Never clean a different one instead.

Agreement to clean one machine does not cover another.

## 2. Scan

```bash
python3 "$S" scan                                # projects folders are found; --projects DIR sets them
python3 "$S" scan --name shop --name shop-api    # a project's parts outside its folder
```

A project's largest parts are often outside its folder: worktrees, build folders in `~/.cache`, disk
images in `/tmp`, Docker images. Search for its product name, repository name and older names.

Tell the user the largest items, what each one is, and what deleting it costs. Correct a wrong guess
plainly ("the project is 2 GB, the caches are 57 GB"). Then ask what may go.

## 3. Prove it before deleting a folder

```bash
python3 "$S" check <path> <path>
```

`CLEAR` means every commit is on a remote as it is now, nothing is uncommitted, stashed or ignored
that a build would not make again, and no process, login service, timer or container uses it.
`HOLD` lists the reasons. Settle each one:

| Reason | Do |
|---|---|
| Uncommitted, stashed or ignored files | Upload them first: [references/backup.md](references/backup.md) |
| Commits on no remote | Fetch and look again. A squashed or rebased branch counts as saved only when its pull request is merged. Otherwise push it |
| Linked worktrees | Check each one, then `git worktree remove` it before the main folder |
| A process, service or container uses it | Tell the user what would stop working and ask, even if they already said to delete the folder. They may not know |
| Changes in a nested repository | Read the diff. A build step may have made them; if you cannot tell, keep them |
| Not a Git repository | Open it and say what it holds. Ask |
| The remote could not be reached | Keep it |

"Delete the repo" means the local copy. Never delete a repository, branch or tag on the remote unless
the user says so in those words.

## 4. Delete what was agreed

- **Folders:** run `check` again just before, because agents and apps keep working. Delete by full path,
  worktrees with `git worktree remove` and no `--force`.
- **Caches:** `python3 "$S" clear pnpm npm gradle`, read the dry run, then the same with `--yes`. It
  holds back a cache that a running install uses or that installed tools link into.
- **Docker:** `clear docker-images docker-build-cache`. Images built on this machine cannot be pulled
  again, so name those first. An image removed from a stopped setup comes back only with a network.
- **Never clear** Docker's disk file, Docker volumes, databases or global tool folders as if they were
  caches. For an unused volume, look inside, say what it holds, and ask.
- **When part of a folder is held,** the rest can still go: `node_modules` and build output can be
  deleted while a service keeps running from the source.

A question ("what about the caches?") is not a yes. Answer it with sizes and costs.

## 5. Report

Give free space before and after, measured, not added up from sizes: projects share disk blocks with the
package caches, so the real gain can be much smaller. Then list what was deleted, what was uploaded
and to which branch, what was kept and why, and what will be slower next time. Finish with the
questions that are still open.
