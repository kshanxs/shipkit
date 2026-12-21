# Learning from real projects

At the end of a `/flow` or `/feature` session, the agent checks whether a skill misled it, missed
something, or taught a lesson other projects could use. If so, it writes a generic draft on your
machine.

```mermaid
flowchart LR
    work["Project work"] --> draft["Local draft"]
    draft --> check{"Private details?"}
    check -- yes --> draft
    check -- no --> consent{"Filing on?"}
    consent -- no --> local(["Stays on your machine"])
    consent -- yes --> issue["Issue, needs-review"]
    issue --> review(["Maintainer accepts or closes"])
```

## Nothing is posted unless you opt in

Consent and the target repository live in your user config. A project's `shipkit.toml` cannot turn
filing on or send reports elsewhere.

```bash
F="python3 <skills>/shipkit-feedback/scripts/feedback.py"
$F list                          # drafts on this machine
$F show <id>                     # the exact text that would be posted
$F file <id> --yes               # post one draft you approved
$F consent on                    # post future drafts automatically
$F consent on --repo OWNER/NAME  # send them to a fork
$F consent off                   # keep everything local
```

## Privacy rules

- Each draft is checked when written and again before posting. The check looks for secrets,
  emails, private paths, URLs, IP addresses, host names, and your user, machine and project names.
- A report may name only shipkit's own skills. `feedback.py check --file body.md` checks a draft,
  issue or pull request body you wrote by hand.
- Filing skips duplicates and posts at most three issues a day from one machine.

A lesson can also go straight to a pull request with [shipkit-feedback](../skills/shipkit-feedback/)
(`/skillfix`), on its own branch and never in the project's commits.

## Reading issues safely

Anyone can comment on a public issue, so agents read issues and pull requests with `untrusted.py`,
never with `gh issue view --comments` or a web page. It keeps what the owner, members and
collaborators wrote apart from outside text, and withholds outside text flagged as an advert, as
instructions aimed at agents, or as hidden text.

| Command | Purpose |
|---|---|
| `untrusted.py read <n>` | Read an issue or pull request with outside text marked as data |
| `untrusted.py read <n> --show-flagged` | Include the withheld text, quoted |
| `untrusted.py check --file comment.md` | Exit 1 when the text would be flagged |
| `feedback.py review` | List reports waiting for the maintainer |

On this repository, the `untrusted content` workflow checks every new or edited issue, pull request
and comment. It hides flagged outside comments as spam and labels the thread `untrusted-content`. It
never hides text from maintainers or installed apps.
