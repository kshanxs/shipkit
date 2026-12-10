"""sim.py against stub_server.py: the plan, a short real run, the thresholds, the guards, the demand estimate and compare."""

from __future__ import annotations

import contextlib
import io
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import sim  # noqa: E402
import stub_server  # noqa: E402

EXAMPLE = SKILL / "references" / "scenario.example.toml"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Harness(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        self.port = free_port()
        self.scenario = self.dir / "load-scenario.toml"
        text = EXAMPLE.read_text().replace("http://localhost:8077", f"http://127.0.0.1:{self.port}")
        self.scenario.write_text(text)

    def tearDown(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def cli(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = sim.main(list(argv))
            except SystemExit as stop:
                code = stop.code if isinstance(stop.code, int) else 2
                out.write(str(stop.code))
        return code, out.getvalue()

    @contextlib.contextmanager
    def stub(self, **options):
        server = stub_server.serve(self.port, **options)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            server.server_close()

    def run_sim(self, profile: str, *extra: str, rps: str = "60", duration: str = "1.5") -> tuple[int, str, Path]:
        out = self.dir / f"out-{profile}"
        code, text = self.cli("run", "--scenario", str(self.scenario), "--profile", profile, "--rps", rps, "--duration", duration, "--out", str(out), *extra)
        return code, text, out

    def edit(self, old: str, new: str) -> None:
        text = self.scenario.read_text()
        self.assertIn(old, text)
        self.scenario.write_text(text.replace(old, new))

    def verdict(self, folder: Path, threshold: str) -> str:
        for line in (folder / "summary.md").read_text().splitlines():
            if line.startswith(f"| {threshold} |"):
                return line.rstrip(" |").rsplit("| ", 1)[1]
        self.fail(f"no threshold row {threshold!r} in\n{(folder / 'summary.md').read_text()}")


class Plan(Harness):
    def test_plan_names_calls_and_sends_nothing(self) -> None:
        code, out = self.cli("plan", "--scenario", str(self.scenario), "--profile", "peak", "--count", "12", "--verbose")
        self.assertEqual(code, 0, out)
        self.assertIn("12 calls planned", out)
        self.assertIn("/api/v1/workspaces/", out)
        self.assertNotIn("{tenant}", out)
        self.assertIn("<redacted>", out)

    def test_a_profile_naming_an_unknown_request_is_refused(self) -> None:
        self.scenario.write_text(self.scenario.read_text().replace('"admin.members" = 0.5', '"admin.gone" = 0.5'))
        code, out = self.cli("plan", "--scenario", str(self.scenario), "--profile", "peak")
        self.assertNotEqual(code, 0)
        self.assertIn("admin.gone", out)


class Run(Harness):
    def test_a_clean_run_passes_its_thresholds_and_writes_its_files(self) -> None:
        with self.stub():
            code, out, folder = self.run_sim("peak", rps="200")
        self.assertEqual(code, 0, out)
        summary = (folder / "summary.md").read_text()
        self.assertIn("| Threshold | Measured | Result |", summary)
        self.assertNotIn("FAIL", summary)
        self.assertEqual(self.verdict(folder, "p95_ms <= 800"), "PASS")
        self.assertIn("member.create_task.replay", summary)
        rows = (folder / "requests.csv").read_text().splitlines()
        self.assertGreater(len(rows), 10)
        self.assertNotIn("NOT-REPLAYED", "\n".join(rows))

    def test_the_abuse_mix_counts_leaks_and_a_safe_api_has_none(self) -> None:
        with self.stub():
            code, out, folder = self.run_sim("abuse")
        self.assertEqual(code, 0, out)
        self.assertIn("0 cross-tenant requests answered 2xx", (folder / "summary.md").read_text())

    def test_a_failing_server_fails_the_error_threshold(self) -> None:
        with self.stub(fail_rate=0.5):
            code, out, folder = self.run_sim("mixed")
        self.assertEqual(code, 1)
        self.assertIn("| error_rate <= 0.01 |", (folder / "summary.md").read_text())
        self.assertIn("FAIL", (folder / "summary.md").read_text())

    def test_a_remote_host_is_refused(self) -> None:
        self.scenario.write_text(self.scenario.read_text().replace(f"http://127.0.0.1:{self.port}", "https://api.example.com"))
        code, out, _ = self.run_sim("peak")
        self.assertNotEqual(code, 0)
        self.assertIn("is not this machine", out)


class Latency(Harness):
    def test_a_slow_server_fails_the_p95_threshold(self) -> None:
        self.edit("p95_ms = 800", "p95_ms = 10")
        with self.stub(delay_ms=40):
            code, out, folder = self.run_sim("peak", rps="200")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.verdict(folder, "p95_ms <= 10"), "FAIL")

    def test_too_few_answers_to_judge_a_percentile_is_said_not_passed(self) -> None:
        with self.stub():
            code, out, folder = self.run_sim("peak")
        self.assertEqual(code, 0, out)
        self.assertTrue(self.verdict(folder, "p99_ms <= 2000").startswith("TOO FEW"), out)
        self.assertTrue(self.verdict(folder, "p95_ms <= 800").startswith("TOO FEW"), out)

    def test_queueing_in_the_client_counts_when_latency_is_felt(self) -> None:
        self.edit("p95_ms = 800", "p95_ms = 200")
        with self.stub(delay_ms=10):
            code, out, folder = self.run_sim("peak", "--concurrency", "1", rps="150", duration="2")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.verdict(folder, "p95_ms <= 200"), "FAIL")

    def test_server_mode_judges_the_answer_alone(self) -> None:
        self.edit("p95_ms = 800", "p95_ms = 200")
        self.edit('measure = "felt"', 'measure = "server"')
        with self.stub(delay_ms=10):
            code, out, folder = self.run_sim("peak", "--concurrency", "1", rps="150", duration="2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.verdict(folder, "p95_ms <= 200"), "PASS")

    def test_a_threshold_for_one_request_kind_fails_on_its_own(self) -> None:
        self.edit("not_replayed = 0", 'not_replayed = 0\n\n[thresholds."member.tasks"]\np95_ms = 0.001')
        self.edit("[profiles]", '[profiles]\ntwo = { "member.tasks" = 1, "member.dashboard" = 1 }')
        with self.stub():
            code, out, folder = self.run_sim("two", rps="300", duration="2")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.verdict(folder, "member.tasks p95_ms <= 0.001"), "FAIL")
        self.assertEqual(self.verdict(folder, "p95_ms <= 800"), "PASS")

    def test_the_warm_up_is_left_out_of_latency(self) -> None:
        self.edit("warmup_s = 0", "warmup_s = 60")
        with self.stub():
            code, out, folder = self.run_sim("peak", rps="200")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.verdict(folder, "p95_ms <= 800"), "TOO FEW (0 answers, needs 200)")

    def test_a_threshold_naming_an_unknown_request_is_refused(self) -> None:
        self.edit("not_replayed = 0", 'not_replayed = 0\n\n[thresholds."member.gone"]\np95_ms = 100')
        code, out = self.cli("plan", "--scenario", str(self.scenario), "--profile", "peak")
        self.assertNotEqual(code, 0)
        self.assertIn("member.gone", out)

    def test_an_unknown_threshold_is_refused(self) -> None:
        self.edit("p99_ms = 2000", "p99_ms = 2000\np95 = 3")
        code, out = self.cli("plan", "--scenario", str(self.scenario), "--profile", "peak")
        self.assertNotEqual(code, 0)
        self.assertIn("p95", out)


class Percentiles(unittest.TestCase):
    def test_nearest_rank(self) -> None:
        values = [float(v) for v in range(100, 0, -1)]
        self.assertEqual(sim.pct(values, 0.5), 50)
        self.assertEqual(sim.pct(values, 0.95), 95)
        self.assertEqual(sim.pct(values, 0.99), 99)
        self.assertEqual(sim.pct([7.0], 0.99), 7)
        self.assertEqual(sim.pct([], 0.95), 0)

    def test_answers_needed(self) -> None:
        self.assertEqual(sim.needed(0.95), 200)
        self.assertEqual(sim.needed(0.99), 1000)

    def test_mann_whitney(self) -> None:
        same = [float(v % 17) for v in range(200)]
        self.assertGreater(sim.mann_whitney(same, list(same)), 0.9)
        self.assertLess(sim.mann_whitney(same, [v + 5 for v in same]), 0.001)
        self.assertEqual(sim.mann_whitney([1.0] * 30, [1.0] * 30), 1.0)


class Compare(Harness):
    def write_run(self, name: str, ms: list[float], status: int = 200) -> Path:
        folder = self.dir / name
        folder.mkdir()
        rows = ["t,request,status,ms,queued_ms,tenant,code,scheduled_s"]
        rows += [f"{i * 0.01:.3f},member.tasks,{status},{v:.1f},0.0,1,,{i * 0.01:.3f}" for i, v in enumerate(ms)]
        (folder / "requests.csv").write_text("\n".join(rows) + "\n")
        return folder

    def test_a_slower_run_is_called_slower_and_fails(self) -> None:
        before = self.write_run("before", [20 + i % 10 for i in range(300)])
        after = self.write_run("after", [30 + i % 10 for i in range(300)])
        code, out = self.cli("compare", "--before", str(before), "--after", str(after))
        self.assertEqual(code, 1, out)
        self.assertIn("| member.tasks |", out)
        self.assertIn("| slower |", out)

    def test_the_same_run_twice_is_the_same(self) -> None:
        ms = [20 + i % 10 for i in range(300)]
        code, out = self.cli("compare", "--before", str(self.write_run("before", ms)), "--after", str(self.write_run("after", ms)))
        self.assertEqual(code, 0, out)
        self.assertIn("| same |", out)
        self.assertNotIn("| slower |", out)

    def test_failed_answers_are_left_out(self) -> None:
        before = self.write_run("before", [20 + i % 10 for i in range(300)])
        after = self.write_run("after", [500.0] * 300, status=500)
        code, out = self.cli("compare", "--before", str(before), "--after", str(after))
        self.assertEqual(code, 0, out)
        self.assertIn("too few", out)


class Demand(Harness):
    def test_demand_multiplies_out_the_population(self) -> None:
        code, out = self.cli("demand", "--scenario", str(self.scenario), "--tenants", "500")
        self.assertEqual(code, 0, out)
        self.assertIn("Estimated demand for 500 tenants", out)
        self.assertIn("plan for", out)

    def test_init_writes_the_example_once(self) -> None:
        target = self.dir / "new.toml"
        self.assertEqual(self.cli("init", "--scenario", str(target))[0], 0)
        self.assertEqual(target.read_text(), EXAMPLE.read_text())
        self.assertIn("nothing written", self.cli("init", "--scenario", str(target))[1])


class Placeholders(unittest.TestCase):
    def test_fill_replaces_every_placeholder(self) -> None:
        import random

        filled = sim.fill({"a": "/t/{tenant}/{rand:1-1}/{n}", "b": ["{other_tenant}"]}, {"tenant": "7", "other_tenant": "9", "n": "3"}, random.Random(1))
        self.assertEqual(filled, {"a": "/t/7/1/3", "b": ["9"]})

    def test_uuid7_carries_its_time(self) -> None:
        value = sim.uuid7(1_700_000_000.0)
        self.assertEqual(value[14], "7")
        self.assertEqual(int(value.replace("-", "")[:12], 16), 1_700_000_000_000)


if __name__ == "__main__":
    unittest.main()
