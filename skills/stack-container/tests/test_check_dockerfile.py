"""check_dockerfile.py: each rule fires on the Dockerfile that breaks it and stays quiet on a clean one.

uv run pytest skills/stack-container
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_dockerfile.py"
sys.path.insert(0, str(SCRIPT.parent))

import check_dockerfile as cd  # noqa: E402

DIGEST = "sha256:" + "a" * 64

CLEAN = f"""\
# syntax=docker/dockerfile:1
FROM golang:1.23@{DIGEST} AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN --mount=type=secret,id=netrc CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12@{DIGEST}
COPY --from=build /out/server /server
USER 65532
ENTRYPOINT ["/server"]
"""

IGNORE = ".git\n.env\n*.log\nnode_modules\n"


class Lint(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".dockerignore").write_text(IGNORE)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rules(self, text: str, name: str = "Dockerfile") -> list[str]:
        path = self.root / name
        path.write_text(text)
        return [f.rule for f in cd.check(path)]

    def test_a_clean_multi_stage_build_passes(self):
        self.assertEqual(self.rules(CLEAN), [])

    def test_shell_form_cmd_and_entrypoint(self):
        self.assertIn(
            "shell-form",
            self.rules(CLEAN.replace('ENTRYPOINT ["/server"]', "ENTRYPOINT /server")),
        )
        self.assertIn(
            "shell-form",
            self.rules(
                CLEAN.replace('ENTRYPOINT ["/server"]', "CMD /server --port 8080")
            ),
        )

    def test_shell_form_in_a_build_stage_does_not_matter(self):
        text = CLEAN.replace(
            "RUN go mod download", "RUN go mod download\nCMD echo build stage"
        )
        self.assertNotIn("shell-form", self.rules(text))

    def test_root_user(self):
        self.assertIn("root-user", self.rules(CLEAN.replace("USER 65532\n", "")))
        self.assertIn("root-user", self.rules(CLEAN.replace("USER 65532", "USER root")))
        self.assertIn("root-user", self.rules(CLEAN.replace("USER 65532", "USER 0:0")))

    def test_a_nonroot_base_image_counts_as_a_user(self):
        text = CLEAN.replace(
            f"static-debian12@{DIGEST}", f"static-debian12:nonroot@{DIGEST}"
        ).replace("USER 65532\n", "")
        self.assertNotIn("root-user", self.rules(text))

    def test_the_final_stage_inherits_the_user_of_the_stage_it_builds_on(self):
        text = f'FROM node:22-slim@{DIGEST} AS base\nUSER node\n\nFROM base\nCMD ["node", "server.js"]\n'
        self.assertNotIn("root-user", self.rules(text))

    def test_unpinned_base_images(self):
        rules = self.rules(CLEAN.replace(f"golang:1.23@{DIGEST}", "golang:1.23"))
        self.assertEqual(rules.count("unpinned-base"), 1)
        self.assertIn(
            "unpinned-base",
            self.rules(CLEAN.replace(f"golang:1.23@{DIGEST}", "golang")),
        )

    def test_scratch_stage_names_and_args_are_not_unpinned(self):
        text = f'ARG BASE=python@{DIGEST}\nFROM $BASE AS a\nFROM a\nFROM scratch\nCOPY --from=a /x /x\nUSER 65532\nCMD ["/x"]\n'
        self.assertNotIn("unpinned-base", self.rules(text))

    def test_secrets_in_arg_and_env(self):
        self.assertIn(
            "secret-in-build-arg",
            self.rules(CLEAN.replace("WORKDIR /src", "ARG NPM_TOKEN\nWORKDIR /src")),
        )
        self.assertIn(
            "secret-in-build-arg",
            self.rules(
                CLEAN.replace("WORKDIR /src", "ENV DB_PASSWORD=hunter2\nWORKDIR /src")
            ),
        )
        self.assertIn(
            "secret-in-build-arg",
            self.rules(
                CLEAN.replace("WORKDIR /src", "ENV API_KEY hunter2\nWORKDIR /src")
            ),
        )

    def test_names_that_only_look_like_secrets_pass(self):
        text = CLEAN.replace(
            "WORKDIR /src",
            "ARG TOKENIZER_MODEL=small\nENV PASSWORD_FILE=/run/secrets/db\nWORKDIR /src",
        )
        self.assertNotIn("secret-in-build-arg", self.rules(text))

    def test_copying_secret_files(self):
        self.assertIn(
            "secret-file-copied",
            self.rules(CLEAN.replace("COPY . .", "COPY . .\nCOPY .env /src/.env")),
        )
        self.assertIn(
            "secret-file-copied",
            self.rules(
                CLEAN.replace("COPY . .", "COPY . .\nADD id_rsa /app/.ssh/id_rsa")
            ),
        )

    def test_apt_without_cleanup_in_the_same_layer(self):
        bad = f'FROM debian:12@{DIGEST}\nRUN apt-get update && apt-get install -y curl\nUSER 1000\nCMD ["curl"]\n'
        self.assertIn("package-cache", self.rules(bad))
        good = bad.replace(
            "apt-get install -y curl",
            "apt-get install -y --no-install-recommends curl \\\n    && rm -rf /var/lib/apt/lists/*",
        )
        self.assertNotIn("package-cache", self.rules(good))
        self.assertIn(
            "package-cache",
            self.rules(bad.replace("apt-get install -y curl", "apk add curl")),
        )
        self.assertNotIn(
            "package-cache",
            self.rules(
                bad.replace(
                    "apt-get install -y curl", "apk add --no-cache curl"
                ).replace("apt-get update && ", "")
            ),
        )

    def test_a_lone_apt_get_update_is_a_stale_cache(self):
        text = f'FROM debian:12@{DIGEST}\nRUN apt-get update\nRUN apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*\nUSER 1000\nCMD ["curl"]\n'
        self.assertIn("package-cache", self.rules(text))

    def test_deleting_in_a_later_layer(self):
        text = CLEAN.replace("COPY . .", "COPY . .\nRUN rm -rf /src/testdata")
        self.assertIn("delete-in-later-layer", self.rules(text))

    def test_installing_dependencies_after_copying_all_source(self):
        text = f'FROM node:22-slim@{DIGEST}\nWORKDIR /app\nCOPY . .\nRUN npm ci\nUSER node\nCMD ["node", "server.js"]\n'
        self.assertIn("cache-order", self.rules(text))
        good = text.replace(
            "COPY . .\nRUN npm ci",
            "COPY package.json package-lock.json ./\nRUN npm ci\nCOPY . .",
        )
        self.assertNotIn("cache-order", self.rules(good))

    def test_dockerignore_missing_or_letting_secrets_in(self):
        (self.root / ".dockerignore").unlink()
        self.assertIn("dockerignore", self.rules(CLEAN))
        (self.root / ".dockerignore").write_text("node_modules\n")
        self.assertIn("dockerignore", self.rules(CLEAN))
        (self.root / ".dockerignore").write_text(IGNORE)
        self.assertNotIn("dockerignore", self.rules(CLEAN))

    def test_an_ignore_file_at_the_repository_root_counts(self):
        (self.root / ".git").mkdir()
        (self.root / "apps/api").mkdir(parents=True)
        self.assertNotIn("dockerignore", self.rules(CLEAN, name="apps/api/Dockerfile"))

    def test_named_copies_only_make_a_missing_ignore_file_a_warning(self):
        (self.root / ".dockerignore").unlink()
        path = self.root / "Dockerfile"
        path.write_text(CLEAN.replace("COPY . .", "COPY cmd/ ./cmd/"))
        self.assertEqual(
            [(f.rule, f.severity) for f in cd.check(path)], [("dockerignore", "warn")]
        )

    def test_a_base_image_from_a_build_arg_has_an_unknown_user(self):
        text = "ARG BASE\nFROM ${BASE}\nCOPY app.py /app/\n"
        self.assertNotIn("root-user", self.rules(text))

    def test_a_per_dockerfile_ignore_file_wins(self):
        (self.root / ".dockerignore").unlink()
        (self.root / "api.Dockerfile.dockerignore").write_text(IGNORE)
        self.assertNotIn("dockerignore", self.rules(CLEAN, name="api.Dockerfile"))

    def test_an_inline_ignore_names_the_rule_it_accepts(self):
        text = CLEAN.replace(f"golang:1.23@{DIGEST}", "golang:1.23")
        text = text.replace(
            "FROM golang",
            "# check-dockerfile: ignore=unpinned-base (Renovate pins it in CI)\nFROM golang",
        )
        self.assertNotIn("unpinned-base", self.rules(text))

    def test_continuations_comments_and_heredocs(self):
        text = CLEAN.replace(
            "RUN go mod download",
            "RUN set -eux; \\\n    # a comment inside a continuation\n    go mod download\nRUN <<EOF\nCMD /not/an/instruction\nEOF",
        )
        self.assertEqual(self.rules(text), [])

    def test_line_numbers_point_at_the_instruction(self):
        path = self.root / "Dockerfile"
        path.write_text(CLEAN.replace('ENTRYPOINT ["/server"]', "ENTRYPOINT /server"))
        (finding,) = cd.check(path)
        self.assertEqual(
            finding.line, CLEAN.splitlines().index('ENTRYPOINT ["/server"]') + 1
        )


class Cli(unittest.TestCase):
    def run_cli(self, *args: str, cwd: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_exit_codes_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".dockerignore").write_text(IGNORE)
            (root / "Dockerfile").write_text(CLEAN)
            ok = self.run_cli("--json", cwd=root)
            self.assertEqual(
                (ok.returncode, json.loads(ok.stdout)["findings"]), (0, [])
            )

            (root / "Dockerfile").write_text(CLEAN.replace("USER 65532\n", ""))
            bad = self.run_cli(cwd=root)
            self.assertEqual(bad.returncode, 1)
            self.assertIn("Dockerfile:", bad.stdout)
            self.assertIn("root-user", bad.stdout)

    def test_warnings_fail_only_with_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".dockerignore").write_text(IGNORE)
            (root / "Dockerfile").write_text(
                CLEAN.replace(f"golang:1.23@{DIGEST}", "golang:1.23")
            )
            self.assertEqual(self.run_cli(cwd=root).returncode, 0)
            self.assertEqual(self.run_cli("--strict", cwd=root).returncode, 1)

    def test_finds_dockerfiles_and_skips_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for p in (
                "Dockerfile",
                "apps/api/Dockerfile",
                "worker.Dockerfile",
                "Containerfile",
                "node_modules/x/Dockerfile",
            ):
                (root / p).parent.mkdir(parents=True, exist_ok=True)
                (root / p).write_text(CLEAN)
            found = [p.relative_to(root).as_posix() for p in cd.find(root)]
            self.assertEqual(
                found,
                [
                    "Containerfile",
                    "Dockerfile",
                    "apps/api/Dockerfile",
                    "worker.Dockerfile",
                ],
            )

    def test_no_dockerfile_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_cli(cwd=Path(tmp))
            self.assertEqual(out.returncode, 2)
            self.assertIn("no Dockerfile", out.stderr)


if __name__ == "__main__":
    unittest.main()
