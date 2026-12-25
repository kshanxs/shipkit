"""clean_slate.py as an agent runs it, in a throwaway home folder with real Git repositories and a stub docker."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "clean_slate.py"
sys.path.insert(0, str(SCRIPT.parent))

import clean_slate  # noqa: E402

DOCKER = """#!/bin/sh
echo "$@" >> "$HOME/docker.log"
case "$1 $2" in
  "system df") echo '{"Type":"Images","Size":"3GB","Reclaimable":"2GB (66%)"}'; echo '{"Type":"Build Cache","Size":"1GB","Reclaimable":"1GB"}';;
  "context show") echo desktop-linux;;
  "ps -aq") [ -f "$HOME/mount" ] && echo abc;;
  "inspect abc") printf '[{"Name":"/shop-db","Mounts":[{"Type":"bind","Source":"%s"}]}]' "$(cat "$HOME/mount")";;
  *) echo "Total reclaimed space: 2GB";;
esac
exit 0
"""


class Base(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(os.path.realpath(folder.name)) / "home"
        (self.home / "bin").mkdir(parents=True)
        (self.home / "projects").mkdir()
        (self.home / "bin/docker").write_text(DOCKER)
        (self.home / "bin/docker").chmod(0o755)
        self.env = {**os.environ, "HOME": str(self.home), "PATH": f"{self.home}/bin:{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": "/dev/null",
                    **{f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in (("NAME", "t"), ("EMAIL", "t@example.com"))}}  # fmt: skip

    def run_it(self, *args: object, code: int = 0) -> str:
        done = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def git(self, where: Path, *args: object) -> str:
        return subprocess.run(["git", "-C", str(where), *map(str, args)], env=self.env, capture_output=True, text=True, check=True).stdout.strip()

    def repo(self, name: str = "shop") -> Path:
        remote, path = self.home / f"{name}.git", self.home / "projects" / name
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], env=self.env, check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(path)], env=self.env, check=True)
        (path / ".gitignore").write_text("node_modules/\n*.local\n")
        self.git(path, "add", "-A")
        self.git(path, "commit", "-qm", "first")
        self.git(path, "remote", "add", "origin", remote)
        self.git(path, "push", "-q", "-u", "origin", "main")
        return path

    def cache(self, where: str) -> Path:
        path = self.home / where
        path.mkdir(parents=True)
        (path / "package.tgz").write_text("x")
        return path


class Check(Base):
    def test_a_pushed_repository_is_clear_and_build_output_does_not_count(self) -> None:
        shop = self.repo()
        (shop / "node_modules/left-pad").mkdir(parents=True)
        (shop / "node_modules/left-pad/index.js").write_text("x")
        self.assertIn("CLEAR", self.run_it("check", shop))

    def test_each_kind_of_work_that_exists_only_here_is_held(self) -> None:
        shop = self.repo()
        (shop / "notes.txt").write_text("x")
        self.git(shop, "stash", "-u")
        (shop / "secrets.local").write_text("x")
        (shop / "new.txt").write_text("x")
        self.git(shop, "switch", "-qc", "feature")
        self.git(shop, "commit", "-q", "--allow-empty", "-m", "only here")
        self.git(shop, "switch", "-q", "main")
        out = self.run_it("check", shop, code=1)
        for reason in ("1 stashed", "1 uncommitted: ?? new.txt", "secrets.local", "only here"):
            self.assertIn(reason, out)

    def test_a_branch_deleted_on_the_remote_no_longer_counts_as_a_copy(self) -> None:
        shop = self.repo()
        self.git(shop, "switch", "-qc", "feature")
        self.git(shop, "commit", "-q", "--allow-empty", "-m", "was pushed")
        self.git(shop, "push", "-q", "origin", "feature")
        self.assertIn("CLEAR", self.run_it("check", shop))
        self.git(self.home / "shop.git", "branch", "-D", "feature")
        self.assertTrue(self.git(shop, "rev-parse", "origin/feature"))  # the saved ref still says it is there
        self.assertIn("was pushed", self.run_it("check", shop, code=1))

    def test_a_worktree_is_judged_on_its_own_and_holds_its_main_folder(self) -> None:
        shop = self.repo()
        (shop / "draft").write_text("x")
        self.git(shop, "stash", "-u")
        tree = self.home / "trees/shop-fix"
        self.git(shop, "worktree", "add", "-q", "-b", "fix", tree)
        self.assertIn("CLEAR", self.run_it("check", tree))  # the stash belongs to the main folder
        self.assertIn("linked worktrees", self.run_it("check", shop, code=1))

    def test_no_remote_an_unreachable_remote_and_no_repository_are_held(self) -> None:
        shop = self.repo()
        self.git(shop, "remote", "set-url", "origin", self.home / "gone.git")
        self.assertIn("could not reach the remote origin", self.run_it("check", shop, code=1))
        self.git(shop, "remote", "remove", "origin")
        self.assertIn("no remote", self.run_it("check", shop, code=1))
        plain = self.home / "projects/plain"
        plain.mkdir()
        self.assertIn("not the top of a Git repository", self.run_it("check", plain, code=1))

    def test_work_in_a_nested_repository_is_held(self) -> None:
        shop, inner = self.repo(), self.repo("inner")
        (shop / ".git/info/exclude").write_text("inner/\n")
        inner = inner.rename(shop / "inner")
        self.assertIn("CLEAR", self.run_it("check", shop))
        (inner / "new.txt").write_text("x")
        self.assertIn("nested repository inner: 1 uncommitted", self.run_it("check", shop, code=1))

    def test_a_process_a_service_and_a_container_hold_it(self) -> None:
        shop = self.repo()
        busy = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=shop)
        self.addCleanup(busy.wait)
        self.addCleanup(busy.kill)
        units = self.home / ".config/systemd/user"
        units.mkdir(parents=True)
        (units / "shop.service").write_text("[Service]\nExecStart=%h/projects/shop/run.sh\n")
        (units / "other.service").write_text("[Service]\nExecStart=%h/projects/shop-two/run.sh\n")
        (self.home / "mount").write_text(f"{shop}/db")
        time.sleep(0.3)
        out = self.run_it("check", shop, code=1)
        self.assertIn(f"in use by process {busy.pid}", out)
        self.assertIn("started from here by shop.service", out)
        self.assertNotIn("other.service", out)
        self.assertIn("mounted by the container shop-db", out)

    def test_the_home_folder_and_links_are_held(self) -> None:
        self.assertIn("holds the home folder", self.run_it("check", self.home, code=1))
        (self.home / "projects/link").symlink_to(self.repo())
        self.assertIn("a link to", self.run_it("check", self.home / "projects/link", code=1))


class Clear(Base):
    def test_nothing_goes_without_yes_and_only_the_named_cache_goes_with_it(self) -> None:
        npm, npx = self.cache(".npm/_cacache"), self.cache(".npm/_npx")
        self.assertIn("Nothing was deleted", self.run_it("clear", "npm"))
        self.assertTrue(npm.exists())
        self.assertIn("cleared npm", self.run_it("clear", "npm", "--yes"))
        self.assertFalse(npm.exists())
        self.assertTrue(npx.exists())

    def test_read_only_folders_go_too(self) -> None:
        store = self.cache(".npm/_cacache")
        store.chmod(0o555)
        self.assertIn("cleared npm", self.run_it("clear", "npm", "--yes"))

    def test_a_cache_that_a_project_links_into_is_held(self) -> None:
        store = self.cache(".local/share/pnpm/store")
        (self.home / "projects/shop/node_modules").mkdir(parents=True)
        (self.home / "projects/shop/node_modules/left-pad").symlink_to(store)
        self.assertIn("would break", self.run_it("clear", "pnpm", "--yes", code=1))
        self.assertTrue(store.exists())

    def test_docker_uses_the_builder_of_the_current_context_and_leaves_volumes(self) -> None:
        self.run_it("clear", "docker-images", "docker-build-cache")
        self.assertNotIn("prune", (self.home / "docker.log").read_text())
        self.run_it("clear", "docker-images", "docker-build-cache", "--yes")
        log = (self.home / "docker.log").read_text()
        self.assertIn("image prune -af", log)
        self.assertIn("buildx prune --builder desktop-linux -af", log)
        self.assertNotIn("volume", log)

    def test_an_unknown_name_is_refused(self) -> None:
        self.assertIn("unknown cache: docker-volumes", self.run_it("clear", "docker-volumes", "--yes", code=2))

    def test_only_a_running_install_counts_as_busy(self) -> None:
        def busy(name: str, command: str) -> bool:
            return bool(re.search(clean_slate.CACHES[name][2], command))

        self.assertTrue(busy("npm", "node /usr/local/bin/npm install left-pad"))
        self.assertTrue(busy("pnpm", "/opt/tools/bin/pnpm --filter web install"))
        self.assertTrue(busy("gradle", "/opt/jdk/bin/java -Xmx2g org.gradle.launcher.daemon.bootstrap.GradleDaemon 8.13"))
        self.assertFalse(busy("npm", "/bin/bash -c echo clear npm and run the rest"))
        self.assertFalse(busy("npm", "/usr/local/bin/pnpm install"))


class Scan(Base):
    def test_it_names_the_machine_and_finds_a_project_outside_its_folder(self) -> None:
        self.cache(".npm/_cacache")
        build = self.home / ".cache/shop-ios-build"
        build.mkdir(parents=True)
        with open(build / "app.bin", "wb") as file:
            file.write(os.urandom(60 * 1024**2))
        data = json.loads(self.run_it("scan", "--name", "SHOP", "--json"))
        self.assertTrue(data["machine"])
        self.assertIn("npm", [row["name"] for row in data["caches"]])
        self.assertIn(str(build), [row["path"] for row in data["named"]])

    def test_a_folder_that_may_not_be_read_is_counted_not_called_slow(self) -> None:
        self.cache("projects/locked")
        fake = self.home / "bin/du"  # prints no size, as for a folder the system protects
        fake.write_text("#!/bin/sh\nexit 1\n")
        fake.chmod(0o755)
        out = self.run_it("scan")
        self.assertIn("folders could not be read", out)
        self.assertNotIn("too slow", out)

    def test_it_runs_from_standard_input_as_over_ssh(self) -> None:
        with open(SCRIPT, "rb") as file:
            done = subprocess.run([sys.executable, "-", "clear", "npm"], stdin=file, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertIn("nothing to clear for npm", done.stdout, done.stderr)


if __name__ == "__main__":
    unittest.main()
