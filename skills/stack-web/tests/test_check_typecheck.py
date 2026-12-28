"""check_typecheck.py: a tsc script that reads a references-only tsconfig is named; one that checks files
is not."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_typecheck  # noqa: E402

SOLUTION = """{
  // the app and its tooling are checked by their own configs
  "files": [],
  "references": [{ "path": "./tsconfig.app.json" },],
}"""
APP = '{ "compilerOptions": { "noEmit": true, "paths": { "@/*": ["./src/*"] } }, "include": ["src/**/*"] }'


class Typecheck(unittest.TestCase):
    def run_on(self, script: str, **files: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(json.dumps({"scripts": {"typecheck": script}}))
            for name, text in {"tsconfig.json": SOLUTION, "tsconfig.app.json": APP, **files}.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check_typecheck.main([tmp])
            return code, out.getvalue()

    def test_commands_that_check_nothing_are_named(self) -> None:
        for script in ("tsc --noEmit", "tsc --noEmit -p .", "vue-tsc --noEmit -p tsconfig.json",
                       "eslint . && npx tsc --noEmit", "tsc --noEmit; vitest run"):
            code, out = self.run_on(script)
            self.assertEqual(code, 1, script)
            self.assertIn('"typecheck"', out, script)

    def test_commands_that_check_files_pass(self) -> None:
        for script in ("tsc -b", "tsc -b && vite build", "tsc --noEmit -p tsconfig.app.json",
                       "tsc --project=ignored --version", "vitest run", "tsc --noEmit src/main.ts"):
            self.assertEqual(self.run_on(script)[0], 0, script)

    def test_a_config_that_includes_files_of_its_own_passes(self) -> None:
        plain = '{ "compilerOptions": { "strict": true }, "include": ["src"] }'
        self.assertEqual(self.run_on("tsc --noEmit", **{"tsconfig.json": plain})[0], 0)

    def test_include_from_a_relative_extends_counts_unless_files_are_the_only_input(self) -> None:
        base = '{ "include": ["src"] }'
        child = '{ "extends": "./base", "files": [], "references": [{ "path": "./tsconfig.app.json" }] }'
        self.assertEqual(self.run_on("tsc --noEmit", **{"tsconfig.json": child, "base.json": base})[0], 0)

    def test_cd_is_followed(self) -> None:
        code, _ = self.run_on("cd web && tsc --noEmit", **{"tsconfig.json": APP, "web/tsconfig.json": SOLUTION})
        self.assertEqual(code, 1)

    def test_an_unreadable_config_is_not_a_pass(self) -> None:
        self.assertEqual(self.run_on("tsc --noEmit", **{"tsconfig.json": "{ nope"})[0], 2)


if __name__ == "__main__":
    unittest.main()
