# Uploading what exists only on this machine

Do this before deleting a checkout that `check` holds back for uncommitted, stashed or ignored files.
It makes backup branches without changing the working tree, the index or the current branch.

## Before you upload

- **Look at the remote.** Push personal or private files only to a private repository:
  `gh repo view --json visibility`. If it is public, ask where they should go.
- **Read the list.** Leave out tokens, keys, `.env` files and local session files, and tell the user
  which files you left out. A secret goes to their password manager, not to Git.
- **An agent's or a person's unfinished work** in a worktree is better committed on its own branch, with
  the hooks on, and pushed. Say in the commit that it is unfinished and was not tested.

## Files that are not committed

```bash
cd <repo>
git ls-files -o --exclude-standard > /tmp/keep.txt       # untracked; then add the ignored ones worth keeping
git diff --name-only --diff-filter=d HEAD >> /tmp/keep.txt   # changed
# read /tmp/keep.txt and remove what must not be uploaded

export GIT_INDEX_FILE="$(mktemp -u)"                     # a throwaway index
git read-tree HEAD
git --literal-pathspecs add -f --pathspec-from-file=/tmp/keep.txt
TREE="$(git write-tree)"
COMMIT="$(git commit-tree "$TREE" -p HEAD -m "chore: back up files that were only on one machine [skip ci]")"
rm -f "$GIT_INDEX_FILE"; unset GIT_INDEX_FILE

git push origin "${COMMIT}:refs/heads/backup/local-files-<date>"
```

Files the user deleted but did not commit stay in this backup, because it starts from `HEAD`.

## Stashes

A stash is a commit, so a branch can hold it, its index and its untracked files. Push each one:

```bash
STASH="$(git rev-parse 'stash@{0}')"
git push origin "${STASH}:refs/heads/backup/stash-<date>"
```

Keep the braces in `${STASH}:refs`. In zsh, `$STASH:r` is a modifier that removes the end of the value,
and the push fails with a confusing "does not match any".

## Prove it arrived

```bash
git ls-remote --heads origin 'backup/*'                  # the same hashes as COMMIT and STASH
while IFS= read -r f; do
  [ "$(git hash-object "$f")" = "$(git rev-parse "${COMMIT}:$f")" ] || echo "differs: $f"
done < /tmp/keep.txt
```

Delete only when the hashes match and nothing differs. `check` keeps saying HOLD for these files,
since they are still uncommitted. Every other reason it gives must be settled first. Tell the user the
branch names.
