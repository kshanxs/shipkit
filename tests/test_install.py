"""install.sh into throwaway projects: every layout, a partial install, links, hooks, re-runs and refusals."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INSTALL = REPO / "install.sh"
SKILLS = sorted(p.parent.name for p in (REPO / "skills").glob("*/SKILL.md"))


def install(target: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(INSTALL), str(target), *args], capture_output=True, text=True)


class Install(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.target = Path(self.dir.name)

    def tearDown(self) -> None:
        self.dir.cleanup()

    def test_all_layouts_get_every_skill_without_tests_and_the_router_resolves(self) -> None:
        result = install(self.target)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for layout in (".claude", ".agents", ".trae"):
            names = sorted(p.parent.name for p in (self.target / layout / "skills").glob("*/SKILL.md"))
            self.assertEqual(names, SKILLS, layout)
            self.assertFalse(list((self.target / layout / "skills").glob("*/tests")), layout)
            self.assertIn(f"check {layout}: in step, every skill resolves", result.stdout)
        self.assertTrue((self.target / ".claude/commands/docs.md").exists())
        self.assertIn("shipkit:skills:start", (self.target / "AGENTS.md").read_text())
        self.assertIn("`docsync`", (self.target / "AGENTS.md").read_text())
        self.assertTrue((self.target / "shipkit.toml").exists())

    def test_installed_scripts_run_from_the_project(self) -> None:
        install(self.target, "--claude")
        env = {**os.environ}
        env.pop("SHIPKIT_ROOT", None)
        for script, args in (
            ("docsync/scripts/check_docs.py", []),
            ("harden/scripts/matrix.py", ["pairs", "who", "network"]),
            ("load-sim/scripts/sim.py", ["plan", "--scenario", str(self.target / ".claude/skills/load-sim/references/scenario.example.toml"), "--profile", "peak", "--count", "3"]),
            ("ship-check/scripts/ship_check.py", ["scaffold"]),
            ("switchboard/scripts/route.py", ["add an endpoint for invoices"]),
            ("switchboard/scripts/kit.py", ["plan", "break", "--tier", "full"]),
            ("switchboard/scripts/kit.py", ["auto", "--request", "run shipkit"]),
        ):
            done = subprocess.run([sys.executable, str(self.target / ".claude/skills" / script), *args], capture_output=True, text=True, cwd=self.target, env=env)
            self.assertEqual(done.returncode, 0, f"{script}: {done.stdout}{done.stderr}")

    def test_a_partial_install_always_brings_the_router(self) -> None:
        result = install(self.target, "--agents", "--skills", "docsync,harden")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        names = sorted(p.parent.name for p in (self.target / ".agents/skills").glob("*/SKILL.md"))
        self.assertEqual(names, ["docsync", "harden", "profile", "switchboard"])
        self.assertFalse((self.target / ".claude").exists())

    def test_a_kit_brings_the_skills_it_runs(self) -> None:
        result = install(self.target, "--claude", "--skills", "kit-break")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        names = sorted(p.parent.name for p in (self.target / ".claude/skills").glob("*/SKILL.md"))
        self.assertEqual(names, ["bug-sweep", "docsync", "harden", "kit-break", "load-sim", "perf-watch", "profile", "ship-check", "suit-up", "switchboard", "triage-report"])
        self.assertTrue((self.target / ".claude/commands/break.md").exists())

    def test_link_makes_claude_and_trae_point_at_agents(self) -> None:
        result = install(self.target, "--all", "--link")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        link = self.target / ".claude/skills/docsync"
        self.assertTrue(link.is_symlink())
        self.assertTrue((link / "SKILL.md").exists())

    def test_hooks_are_added_once(self) -> None:
        install(self.target, "--claude", "--hooks")
        install(self.target, "--claude", "--hooks")
        settings = json.loads((self.target / ".claude/settings.json").read_text())
        self.assertEqual(len(settings["hooks"]["UserPromptSubmit"]), 1)
        self.assertEqual(len(settings["hooks"]["Stop"]), 1)

    def test_a_skill_shipkit_did_not_install_is_left_alone(self) -> None:
        mine = self.target / ".claude/skills/docsync"
        mine.mkdir(parents=True)
        (mine / "SKILL.md").write_text("---\nname: docsync\ndescription: mine\n---\n")
        result = install(self.target, "--claude")
        self.assertIn("skip", result.stdout)
        self.assertEqual((mine / "SKILL.md").read_text(), "---\nname: docsync\ndescription: mine\n---\n")

    def plant_old_skill(self, layout: str) -> Path:
        """A skill an earlier shipkit installed and this one no longer ships (a renamed skill)."""
        old = self.target / layout / "skills/retired-skill"
        old.mkdir(parents=True)
        (old / "SKILL.md").write_text("---\nname: retired-skill\ndescription: old\n---\n")
        (old / ".shipkit").write_text("shipkit 0.1.0\n")
        return old

    def test_a_rerun_removes_skills_shipkit_installed_and_no_longer_ships(self) -> None:
        old = self.plant_old_skill(".claude")
        mine = self.target / ".claude/skills/my-own-notes"
        mine.mkdir(parents=True)
        (mine / "notes.md").write_text("mine")
        link = self.target / ".claude/skills/my-link"
        link.symlink_to("../../somewhere/else")
        dry = install(self.target, "--claude", "--dry-run")
        self.assertIn("would remove .claude/skills/retired-skill", dry.stdout)
        self.assertTrue(old.exists())
        result = install(self.target, "--claude")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("remove .claude/skills/retired-skill: shipkit no longer ships it", result.stdout)
        self.assertFalse(old.exists())
        self.assertEqual((mine / "notes.md").read_text(), "mine")
        self.assertTrue(link.is_symlink())

    def test_a_rerun_with_link_removes_the_old_copy_and_its_links(self) -> None:
        self.assertEqual(install(self.target, "--all", "--link").returncode, 0)
        old = self.plant_old_skill(".agents")
        links = [self.target / layout / "skills/retired-skill" for layout in (".claude", ".trae")]
        for link in links:
            link.symlink_to("../../.agents/skills/retired-skill")
        result = install(self.target, "--all", "--link")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(old.exists())
        for link in links:
            self.assertFalse(link.is_symlink() or link.exists(), link)

    def test_a_partial_install_keeps_the_other_skills_shipkit_still_ships(self) -> None:
        self.assertEqual(install(self.target, "--claude").returncode, 0)
        old = self.plant_old_skill(".claude")
        result = install(self.target, "--claude", "--skills", "docsync")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        names = sorted(p.parent.name for p in (self.target / ".claude/skills").glob("*/SKILL.md"))
        self.assertEqual(names, SKILLS)
        self.assertFalse(old.exists())

    def test_a_project_with_its_own_skill_installs_and_the_check_still_catches_ours(self) -> None:
        for layout, args in ((".claude", ["--claude"]), (".agents", ["--all", "--link"])):
            with self.subTest(layout), tempfile.TemporaryDirectory() as folder:
                target = Path(folder)
                mine = target / layout / "skills/my-skill/SKILL.md"
                mine.parent.mkdir(parents=True)
                mine.write_text("---\nname: my-skill\ndescription: mine\n---\n")
                result = install(target, *args)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(mine.read_text(), "---\nname: my-skill\ndescription: mine\n---\n")
                # A skill shipkit put there that the router does not know is still an error.
                (mine.parent / ".shipkit").write_text("shipkit 0\n")
                route = target / layout / "skills/switchboard/scripts/route.py"
                done = subprocess.run([sys.executable, str(route), "--check"], capture_output=True, text=True)
                self.assertEqual(done.returncode, 1)
                self.assertIn("my-skill: a skill with no entry", done.stdout)

    def test_a_slash_command_the_user_wrote_is_kept_and_named(self) -> None:
        mine = self.target / ".claude/commands/ui.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("my own ui command\n")
        broken = mine.parent / "api.md"
        broken.symlink_to("nowhere.md")
        for _ in range(2):  # a first install and an update
            result = install(self.target, "--claude")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(mine.read_text(), "my own ui command\n")
            self.assertIn("kept .claude/commands/ui.md", result.stdout)
            self.assertTrue(broken.is_symlink() and not broken.exists())
            self.assertIn("@suit", result.stdout)
        self.assertIn("suit-up", (mine.parent / "suit.md").read_text())
        # /ui is the user's command now, so the router does not answer it with suit-up; @ui still does.
        script = self.target / ".claude/skills/switchboard/scripts/route.py"
        ask = lambda text: subprocess.run([sys.executable, str(script), text], capture_output=True, text=True).stdout  # noqa: E731
        self.assertNotIn("suit-up", ask("/ui do it"))
        self.assertIn("suit-up", ask("@ui do it"))

    def test_an_outdated_generated_command_is_still_updated(self) -> None:
        install(self.target, "--claude")
        command = self.target / ".claude/commands/ui.md"
        fresh = command.read_text()
        command.write_text(fresh + "old text\n")
        result = install(self.target, "--claude")
        self.assertEqual(command.read_text(), fresh)
        self.assertNotIn("kept", result.stdout)

    def test_an_existing_config_is_kept_and_unknown_skills_are_refused(self) -> None:
        (self.target / "shipkit.toml").write_text("# mine\n")
        install(self.target, "--claude")
        self.assertEqual((self.target / "shipkit.toml").read_text(), "# mine\n")
        self.assertNotEqual(install(self.target, "--skills", "nonsense").returncode, 0)

    def test_the_config_is_written_from_what_the_project_is(self) -> None:
        for path, text in {
            "server/pyproject.toml": '[project]\nname = "x"\ndependencies = ["fastapi"]\n',
            "server/app/main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
            "web/package.json": '{"name": "web", "private": true, "devDependencies": {"vite": "7"}}\n',
            "web/vite.config.ts": "export default {}\n",
        }.items():
            (self.target / path).parent.mkdir(parents=True, exist_ok=True)
            (self.target / path).write_text(text)
        result = install(self.target, "--claude")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        config = (self.target / "shipkit.toml").read_text()
        self.assertIn('api_dir = "server"', config)
        self.assertIn('web_dirs = ["web"]', config)
        self.assertIn('money = "none"', config)
        self.assertIn('tenancy = "single-user"', config)
        self.assertIn("tiers = []", config)
        self.assertNotIn("Enterprise", config)
        self.assertIn("/profile", result.stdout)

    def test_the_saas_preset_is_opt_in(self) -> None:
        result = install(self.target, "--claude", "--preset", "saas")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.target / "shipkit.toml").read_text(), (REPO / "shipkit.example.toml").read_text())
        self.assertNotEqual(install(self.target, "--preset", "enterprise").returncode, 0)

    def test_dry_run_changes_nothing(self) -> None:
        result = install(self.target, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(self.target.iterdir()), [])

    def test_dry_run_says_would_and_never_claims_it_wrote(self) -> None:
        result = install(self.target, "--dry-run", "--hooks")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would write shipkit.toml", result.stdout)
        self.assertIn(f"Claude Code: would install {len(SKILLS)} of {len(SKILLS)} skills in .claude/skills", result.stdout)
        for line in result.stdout.splitlines():
            self.assertFalse(line.strip().startswith(("wrote", "installed")) or ": installed" in line, line)
            self.assertNotIn("Done.", line)
        self.assertIn("Dry run: nothing was written.", result.stdout)
        self.assertEqual(list(self.target.iterdir()), [])

    def test_the_count_is_what_was_installed_and_skips_are_listed(self) -> None:
        mine = self.target / ".claude/skills/docsync"
        mine.mkdir(parents=True)
        (mine / "SKILL.md").write_text("---\nname: docsync\ndescription: mine\n---\n")
        total = len(SKILLS)
        dry = install(self.target, "--claude", "--dry-run")
        self.assertIn(f"Claude Code: would install {total - 1} of {total} skills in .claude/skills (1 skipped)", dry.stdout)
        result = install(self.target, "--claude")
        self.assertIn(f"Claude Code: installed {total - 1} of {total} skills in .claude/skills (1 skipped)", result.stdout)
        self.assertIn("Skipped (exist and were not installed by shipkit; use --force to replace them):\n  .claude/skills/docsync\n", result.stdout)
        clean = install(self.target, "--agents")
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        self.assertIn(f"Codex / Antigravity / Grok Build / Muse Code: installed {total} of {total} skills in .agents/skills\n", clean.stdout)
        self.assertNotIn("Skipped", clean.stdout)


if __name__ == "__main__":
    unittest.main()
