"""ketchup.py gather: branch state, overlap, trial rebase (which never moves the branch), PRs through gh, handoff rows."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ketchup.py"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
}  # fmt: skip


class Gather(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        top = Path(self.folder.name)
        self.bin = top / "bin"
        self.bin.mkdir()
        self.env = {**os.environ, **GIT_ENV, "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}"}
        self.stub_gh("[]")
        self.origin, self.repo = top / "origin.git", top / "work"
        self.git(top, "init", "--quiet", "--bare", "--initial-branch=main", str(self.origin))
        self.git(top, "clone", "--quiet", str(self.origin), str(self.repo))
        self.commit("app.py", "one\ntwo\nthree\n", "start")
        self.git(self.repo, "push", "--quiet", "origin", "HEAD:main")
        self.git(self.repo, "remote", "set-head", "origin", "main")
        self.git(self.repo, "switch", "--quiet", "-c", "feature")

    def tearDown(self) -> None:
        self.folder.cleanup()

    def git(self, cwd: Path, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=cwd, env=self.env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, name: str, text: str, message: str) -> None:
        (self.repo / name).write_text(text)
        self.git(self.repo, "add", name)
        self.git(self.repo, "commit", "--quiet", "-m", message)

    def on_main(self, name: str, text: str) -> None:
        """Someone else pushes to main."""
        self.git(self.repo, "switch", "--quiet", "main")
        self.commit(name, text, f"main: {name}")
        self.git(self.repo, "push", "--quiet", "origin", "main")
        self.git(self.repo, "reset", "--quiet", "--hard", "HEAD~1")
        self.git(self.repo, "switch", "--quiet", "feature")

    def stub_gh(self, payload: str, code: int = 0) -> None:
        gh = self.bin / "gh"
        gh.write_text(f"#!/bin/sh\ncat <<'EOF'\n{payload}\nEOF\nexit {code}\n")
        gh.chmod(0o755)

    def gather(self, *args: str, cwd: Path | None = None) -> tuple[int, dict | str]:
        result = subprocess.run([sys.executable, str(SCRIPT), "gather", *args], cwd=cwd or self.repo, env=self.env, capture_output=True, text=True)
        return result.returncode, (json.loads(result.stdout) if result.returncode == 0 else result.stderr)

    def test_a_fresh_branch_with_work_on_both_sides_rebases_clean(self) -> None:
        self.commit("feature.py", "new\n", "feature")
        self.on_main("other.py", "theirs\n")
        code, out = self.gather("--trial")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["repo"]["base"], "origin/main")
        self.assertEqual((out["branch"]["ahead"], out["branch"]["behind"]), (1, 1))
        self.assertEqual(out["overlap"], [])
        self.assertEqual(out["trial"], {"result": "clean"})
        self.assertEqual(out["prs"], [])
        self.assertNotIn("already-in-base", out["signals"])

    def test_a_conflicting_trial_reports_the_file_and_leaves_the_branch_and_worktrees_alone(self) -> None:
        self.commit("app.py", "one\nOURS\nthree\n", "ours")
        self.on_main("app.py", "one\nTHEIRS\nthree\n")
        head = self.git(self.repo, "rev-parse", "HEAD")
        code, out = self.gather("--trial")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["trial"], {"result": "conflict", "files": ["app.py"]})
        self.assertEqual(out["overlap"], ["app.py"])
        self.assertIn("rebase-conflicts", out["signals"])
        self.assertEqual(self.git(self.repo, "rev-parse", "HEAD"), head)
        self.assertEqual(self.git(self.repo, "branch", "--show-current"), "feature")
        self.assertEqual(len(self.git(self.repo, "worktree", "list").splitlines()), 1)

    def test_work_already_squashed_into_main_is_flagged(self) -> None:
        self.commit("feature.py", "new\n", "feature")
        self.on_main("feature.py", "new\n")
        code, out = self.gather()
        self.assertEqual(code, 0, out)
        self.assertTrue(out["branch"]["already_in_base"])
        self.assertIn("already-in-base", out["signals"])
        self.assertIsNone(out["trial"])

    def test_uncommitted_and_unpushed_work_is_listed(self) -> None:
        self.git(self.repo, "push", "--quiet", "-u", "origin", "feature")
        self.commit("feature.py", "new\n", "feature")
        (self.repo / "notes.txt").write_text("mine\n")
        code, out = self.gather("--no-fetch")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["branch"]["unpushed"], 1)
        self.assertEqual(out["branch"]["dirty"], ["notes.txt"])
        self.assertIn("unpushed-commits", out["signals"])
        self.assertIn("uncommitted-changes", out["signals"])

    def test_pull_requests_carry_their_state_and_check_counts(self) -> None:
        self.stub_gh(json.dumps([
            {"number": 7, "title": "Add feature", "state": "OPEN", "isDraft": False, "url": "https://example.com/pr/7",
             "author": {"login": "someone"}, "reviewDecision": "APPROVED", "mergedAt": None,
             "statusCheckRollup": [{"conclusion": "SUCCESS"}, {"conclusion": "FAILURE"}, {"state": "PENDING"}]},
            {"number": 5, "title": "Old try", "state": "MERGED", "isDraft": False, "url": "https://example.com/pr/5",
             "author": {"login": "someone"}, "reviewDecision": None, "mergedAt": "2026-12-01", "statusCheckRollup": []},
        ]))  # fmt: skip
        code, out = self.gather()
        self.assertEqual(code, 0, out)
        self.assertEqual(out["prs"][0]["checks"], {"pass": 1, "fail": 1, "pending": 1})
        self.assertEqual(out["prs"][0]["review"], "APPROVED")
        self.assertIn("checks-failing #7", out["signals"])
        self.assertIn("pr-merged #5", out["signals"])

    def test_a_failing_gh_gives_null_and_its_first_error_line(self) -> None:
        gh = self.bin / "gh"
        gh.write_text("#!/bin/sh\necho 'no GitHub remote found' >&2\necho 'more detail' >&2\nexit 1\n")
        code, out = self.gather()
        self.assertEqual(code, 0, out)
        self.assertIsNone(out["prs"])
        self.assertEqual(out["prs_note"], "no GitHub remote found")

    def test_the_newest_handoff_rows_are_read(self) -> None:
        (self.repo / "HANDOFF.md").write_text(textwrap.dedent("""\
            # Handoff

            ## Now

            Building.

            ## Work log

            | Date | Entry | Agent | Area | What changed | Links | Next step | Status |
            |---|---|---|---|---|---|---|---|
            | 2026-12-21 | Newest | Claude | Dev | B | | C | Done |
            | 2026-12-20 | Older | Claude | Dev | A | | B | Done |
            | 2026-12-19 | Oldest | Claude | Dev | 0 | | A | Done |
            """))
        code, out = self.gather("--handoff-rows", "2")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(out["handoff"]["rows"]), 2)
        self.assertIn("Newest", out["handoff"]["rows"][0])

    def test_outside_a_repository_it_exits_2(self) -> None:
        outside = Path(self.folder.name) / "plain"
        outside.mkdir()
        code, err = self.gather(cwd=outside)
        self.assertEqual(code, 2)
        self.assertIn("not a git repository", err)


if __name__ == "__main__":
    unittest.main()
