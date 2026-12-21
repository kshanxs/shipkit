---
name: ketchup
description: "Catch the user up on a thread or branch in plain words: what changed since their last message (or since the branch split, for an old thread), whether the work is still needed, and every call waiting on them with a pick, the evidence and the risk, so they can decide from the reply alone. Read-only until they approve; then it drops the work (closes its own PRs, cleans up what it started) or continues it (pushes the checked rebase). Use when the user says '/ketchup', 'catch up', 'catch me up', 'what did I miss', 'what changed while I was away' or returns to an old thread."
---

# Ketchup

Get the user back into the work with the least reading, then let one "yes" settle it. Assume they
remember their last message and nothing after it. Notifications and subagent results are not their
messages. `$SK` is the skills folder this skill is installed in.

Three steps. Only the third one writes anything, and only after the user approves it.

## 1. Gather (read-only)

Change no code, start no app or job, post nothing. Collect:

- **The window.** Everything since the user's last message in this chat: your own work, subagent
  reports, messages from anyone else. If the chat is new or the thread is old, the window is the
  branch since it split from the default branch, plus the newest `HANDOFF.md` rows if the project
  keeps one (the `handoff` skill writes that file; this skill only reads it).
- **The live facts**, never from memory:

  ```bash
  python3 $SK/ketchup/scripts/ketchup.py gather --trial
  ```

  It fetches, then prints JSON: ahead and behind the base, whether every commit is already in the
  base, unpushed and uncommitted work, the paths both sides changed (`overlap`), the branch's pull
  requests with review and check state (through `gh`, or null with the reason), a trial rebase in a
  throwaway worktree, the newest handoff rows, and `signals` for the verdict. Check the state of
  any other PR, CI run or agent this chat touched the same way: ask the forge or the agent now.
- **Is it still needed.** Was our PR merged or closed (`pr-merged`, `pr-closed`)? Is every commit
  already in the base (`already-in-base`)? Does the problem still exist on the default branch, or was
  it fixed, removed or made moot by newer code? Is someone else further along (a merged fix or a
  further-along open PR)? Is it still worth the user's attention?
- **Will it still fit.** A clean trial rebase does not prove the change still fits. Read the base's
  changes to the `overlap` paths for changed APIs, invariants, and moved or deleted code. Run the
  focused tests for the touched area in a throwaway worktree on the rebased copy.

Check each number you will show against the fact it came from, and say so when you correct one.

## 2. Report and verdict

**The verdict.** DROP only when the evidence is clear. CONTINUE when the work is still needed or the
call is borderline. If the goal still holds but the code no longer fits the base, the verdict is
CONTINUE with a rewrite: name the smallest rewrite that would work, and push nothing.

**Voice.** Plain words, short sentences, like one person catching up another. Say what changed for
the user, not how you did it: "the tests pass", not "CI is green". Leave out hashes, file paths,
commands, build numbers and test counts unless the user needs one to act. Call each PR, branch or
agent by a name the user knows. A fact that needs context gets the context, or is left out.

**Shape**, in this order:

1. **One sentence** naming what waits on the user, or saying nothing does. If nothing happened and
   nothing waits, say so and stop.
2. **Pictures first.** The screenshots and recordings the work produced, inline. Then at most one
   diagram, when a picture explains more than sentences: how a change works, a PR stack with each
   PR's state, a before and after. Mermaid, at most six boxes of at most eight words each, labels in
   words a person would say. Never a status list, a list of action items, or boxes with nothing
   connecting them. A Markdown table is not a picture. Never draw a screen you did not capture or a
   number you do not have.
3. **What happened**, under 100 words: one bullet per thing the user asked for, saying what came of
   it and whether it is done, running, failed or not checked. Write it as you would say it ("Search
   was slow from a missing index"), name any bug found and fixed on the way, and never mark done
   something that still waits on the user. A visible change with no screenshot says "No screenshot
   yet" and what changed on screen. Then at most three lines that change what the user knows or
   must do, and one line for work left that you can do yourself.
4. **The calls.** Only steps the user alone can take: an approval, a product choice, an action that
   cannot be undone, access you lack. Include calls raised before their last message that still
   wait. Never invent one. The **first call is the verdict**: Drop or Continue, the pick, and the
   evidence. Then list exactly what approving it will do (each PR closed, each comment, the push).

   Each call is one bullet of about 30 words: the call, your pick, what it changes for users, the
   evidence, and the risk, even when low ("Low risk: only the colors change"). When items share a
   call (five PRs waiting to merge), write the call and the pick once, then one bullet per item,
   riskiest first. A choice between options gives each option's gain and cost instead of a risk
   line. Write "unknown" for a fact you do not have. Name the PR, issue or agent each call is
   about. Say what waiting costs only when it is more than a delay: a deadline, lost data.

Spend the words on the calls, not the story. Never cut a call or swap it for a count or a link to
stay short: the reply alone must be enough to decide.

## 3. Act (after the user approves)

Do only what the approved call listed. If the user changes a call, do the changed version.

**DROP**

1. **Close** this thread's own open PRs and the issues it opened, each with a one-line reason. When
   another person's open PR replaces ours, leave the shared issue open for their PR to close.
2. **Tell them.** On the replacing PR, one comment: ours (linked) was closed in favor of theirs, and
   to tell the user directly if theirs will not merge. Write as the user's agent, plainly, with no
   mention of tools.
3. **Clean up** what this work started (dev servers, watchers, tunnels, preview processes, temporary
   databases and branches), only by a recorded handle: a task ID, a PID whose command line you
   checked, a database or branch name. Never by port, process name or pattern. Leave shared data,
   anything without a handle, and the user's uncommitted files alone, and list them. Stop watching
   the PR if the host has a watch.
4. **Settle.** If every close and comment worked and the host can settle or archive the thread,
   settle it as the last action, then give a short receipt. On any failure, report the blocker and
   leave the thread open.

**CONTINUE**

1. Rebase onto the freshly fetched base. Use a throwaway worktree if the user has uncommitted edits
   in the current one, and leave those edits untouched.
2. Compare old and new with `git range-diff <old head>...HEAD`: the same changes,
   nothing lost. Run the focused tests again.
3. Push with `git push --force-with-lease=<branch>:<old head SHA>`. A branch with no PR yet is
   rebased locally and not pushed.
4. Leave the thread open and finish with four lines: **what this is** (the problem and why it still
   matters), **where it's at** (PR, what is built, CI and review now), **what's left** (one to three
   real blockers), **next step** (one action or decision, your pick first).

**Never:** merge or close someone else's PR, push a rewrite the user has not seen, force-push
without a lease, or touch the user's uncommitted files.
