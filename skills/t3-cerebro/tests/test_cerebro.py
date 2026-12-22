"""cerebro.py as an agent runs it: a stub `t3`, a throwaway data folder, and the command's output."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "cerebro.py"
ENV = "env-1"


def ago(**delta: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(**delta)).isoformat()


def ahead(**delta: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(**delta)).isoformat()


def account(rest: str, driver: str, session: float, weekly: float, checked: str | None = None, weekly_resets: str | None = None) -> dict:
    return {"id": f"{ENV}:{rest}", "driver": driver, "email": "someone@example.com", "limits": {"checkedAt": checked or ago(minutes=2), "windows": [
        {"kind": "session", "remainingPercent": session, "resetsAt": ahead(hours=4), "windowDurationMins": 300},
        {"kind": "weekly", "remainingPercent": weekly, "resetsAt": weekly_resets or ahead(days=4), "windowDurationMins": 10080}]}}  # fmt: skip


def level(cost: float, score: float) -> dict:
    return {"cost": cost, "small": score, "research": score, "code": score, "hard": score}


CARDS = {"index": "test-1", "models": {
    "claude-big": {"drivers": ["claudeAgent"], "sources": ["x"], "levels": {"high": level(20, 100), "low": level(8, 80)}},
    "gpt-mid": {"drivers": ["codex"], "sources": ["x"], "levels": {"high": level(9, 90), "low": level(3, 60)}},
    "gemini-fast": {"drivers": ["antigravity"], "sources": ["x"], "levels": {"high": level(2, 78), "low": level(1, 55)}},
}}  # fmt: skip


class Case(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        stub = self.dir / "t3"
        stub.write_text(f'#!/bin/sh\n[ "$1" = usage ] && exec cat "{self.dir}/limits.json"\nexec cat "{self.dir}/thread.json"\n')
        stub.chmod(0o755)
        self.env = {**os.environ, "HOME": str(self.dir), "SHIPKIT_T3": str(stub), "SHIPKIT_CEREBRO_DIR": str(self.dir / "data")}
        for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):
            self.env.pop(name, None)
        self.limits(account("codex", "codex", 100, 80), account("antigravity", "antigravity", 100, 70),
                    account("hub:a@example.com", "claudeAgent", 100, 0), account("hub:b@example.com", "claudeAgent", 90, 72))  # fmt: skip

    def limits(self, *accounts: dict) -> None:
        (self.dir / "limits.json").write_text(json.dumps({"accounts": accounts}))

    def run_it(self, *args: str, stdin: str = "", code: int = 0) -> str:
        done = subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True, env=self.env)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout if code == 0 else done.stderr

    def learn(self, cards: dict = CARDS, *flags: str, code: int = 0) -> str:
        path = self.dir / "cards.json"
        path.write_text(json.dumps(cards))
        return self.run_it("learn", "--file", str(path), *flags, code=code)

    def pick(self, task: str, *flags: str) -> dict:
        return json.loads(self.run_it("pick", "--task", task, "--json", *flags))["pick"]

    def record(self, model: str, effort: str, result: str, *flags: str, task: str = "code") -> None:
        self.run_it("record", "--task", task, "--result", result, "--checked-by", "tests", "--model", model, "--effort", effort, *flags)

    def ask(self, instance: str | None, model: str = "gpt-mid", role: str = "implementation", **target: object) -> str:
        args: dict = {"task": "do it", "role": role}
        if instance:
            args["target"] = {"providerInstanceId": instance, "model": model, **target}
        return self.run_it("hook", stdin=json.dumps({"tool_name": "mcp__t3-code__delegate_task", "tool_input": args}))


class Quota(Case):
    def status(self) -> dict:
        return json.loads(self.run_it("status", "--json"))

    def test_the_tightest_window_decides(self) -> None:
        self.limits(account("codex", "codex", 100, 0), account("antigravity", "antigravity", 100, 14))
        self.assertEqual({k: v["status"] for k, v in self.status().items()}, {"codex": "exhausted", "antigravity": "low"})

    def test_a_shared_source_uses_its_best_account_and_never_shows_an_address(self) -> None:
        self.assertEqual(self.status()["claudeAgent"]["left"], 72)
        text = self.run_it("status")
        self.assertIn("1 of 2 accounts usable", text)
        self.assertNotIn("@", text)

    def test_an_old_reading_is_unknown_unless_it_was_exhausted(self) -> None:
        self.limits(account("codex", "codex", 100, 90, ago(hours=3)), account("antigravity", "antigravity", 100, 0, ago(hours=3)))
        self.assertEqual({k: v["status"] for k, v in self.status().items()}, {"codex": "unknown", "antigravity": "exhausted"})

    def test_a_window_that_reset_or_is_about_to_does_not_hold_a_provider_back(self) -> None:
        self.limits(account("codex", "codex", 100, 0, weekly_resets=ago(minutes=1)), account("antigravity", "antigravity", 100, 14, weekly_resets=ahead(hours=2)))
        self.assertEqual({v["status"] for v in self.status().values()}, {"available"})

    def test_a_cooldown_takes_a_provider_out(self) -> None:
        self.run_it("cooldown", "codex")
        self.assertEqual(self.status()["codex"]["status"], "exhausted")


class Pick(Case):
    def setUp(self) -> None:
        super().setUp()
        self.learn()

    def test_the_cheapest_good_enough_choice_wins(self) -> None:
        self.assertEqual(self.pick("small")["target"], {"providerInstanceId": "antigravity", "model": "gemini-fast", "options": {"thought_level": "low"}})
        self.assertEqual(self.pick("code")["effort"], "high")
        self.assertEqual(self.pick("hard")["target"], {"providerInstanceId": "codex", "model": "gpt-mid", "options": {"reasoningEffort": "high"}})

    def test_low_quota_loses_to_a_dearer_choice_with_quota(self) -> None:
        self.limits(account("codex", "codex", 100, 14), account("claudeAgent", "claudeAgent", 90, 72))
        self.assertEqual(self.pick("hard")["target"]["model"], "claude-big")

    def test_a_family_can_be_left_out_for_an_independent_review(self) -> None:
        self.assertEqual(self.pick("hard", "--not-family", "gpt")["target"]["model"], "claude-big")

    def test_one_failure_changes_nothing_and_many_do(self) -> None:
        self.record("gemini-fast", "high", "pass")
        self.record("gemini-fast", "high", "fail")
        self.record("gpt-mid", "high", "fail", task="hard")
        self.record("claude-big", "high", "fail", task="hard")
        self.assertEqual(self.pick("hard", "--not-family", "gpt")["target"]["model"], "claude-big")
        for _ in range(6):
            self.record("gemini-fast", "high", "fail")
        self.assertNotEqual(self.pick("code")["target"]["model"], "gemini-fast")

    def test_checked_passes_can_lift_a_cheap_choice_over_the_bar(self) -> None:
        for _ in range(10):
            self.record("gemini-fast", "low", "pass")
        self.assertEqual((self.pick("code")["target"]["model"], self.pick("code")["effort"]), ("gemini-fast", "low"))

    def test_speed_decides_only_when_asked_and_only_among_good_enough_choices(self) -> None:
        for minutes in ("4", "5", "60"):
            self.record("gpt-mid", "high", "pass", "--minutes", minutes)
            self.record("gemini-fast", "high", "pass", "--minutes", "30")
            self.record("gemini-fast", "low", "fail", "--minutes", "1")
        self.assertEqual(self.pick("code")["target"]["model"], "gemini-fast")
        fast = self.pick("code", "--prefer", "speed")
        self.assertEqual((fast["target"]["model"], fast["minutes"]), ("gpt-mid", 5))

    def test_nothing_usable_exits_1(self) -> None:
        self.limits(account("codex", "codex", 100, 0))
        self.assertIn("no researched model", self.run_it("pick", "--task", "code", code=1))


class Learn(Case):
    def test_new_and_old_models_are_missing_and_a_version_is_its_own_model(self) -> None:
        self.learn()
        self.assertEqual(self.run_it("missing", "gpt-mid", "gpt-mid-2").split(), ["gpt-mid-2"])
        path = self.dir / "data" / "models.json"
        path.write_text(path.read_text().replace(datetime.now(timezone.utc).date().isoformat(), "2020-01-01"))
        self.assertEqual(self.run_it("missing", "gpt-mid").split(), ["gpt-mid"])

    def test_scales_do_not_mix(self) -> None:
        self.learn()
        other = {**CARDS, "index": "test-2"}
        self.assertIn("scales do not mix", self.learn(other, code=2))
        self.learn(other, "--replace-all")

    def test_a_bad_card_is_refused(self) -> None:
        for card in ({}, {"drivers": ["codex"], "levels": {"low": level(1, 1)}}, {"drivers": ["codex"], "sources": ["x"], "levels": {"low": level(0, 50)}}):
            self.learn({"index": "test-1", "models": {"m": card}}, code=2)
        self.assertFalse((self.dir / "data" / "models.json").exists())

    def test_a_child_thread_gives_the_model_and_the_time(self) -> None:
        thread = {"model": "gpt-mid", "providerInstanceId": "codex", "status": "completed", "runCount": 1,
                  "createdAt": "2026-01-01T10:00:00Z", "updatedAt": "2026-01-01T10:12:00Z"}  # fmt: skip
        base = ("record", "--task", "code", "--result", "pass", "--checked-by", "review", "--effort", "high", "--thread", "t-1")
        (self.dir / "thread.json").write_text(json.dumps({"thread": thread}))
        self.assertIn("gpt-mid at high, 12 min", self.run_it(*base))
        (self.dir / "thread.json").write_text(json.dumps({"thread": {**thread, "runCount": 2}}))
        self.assertIn("no time", self.run_it(*base))
        self.assertIn("2 of 2 tries passed, median 12 min", self.run_it("results"))


class Hook(Case):
    def test_a_fine_choice_passes_in_silence(self) -> None:
        self.learn()
        self.assertEqual(self.ask("codex", options={"reasoningEffort": "high"}), "")
        self.assertEqual(self.ask(None), "")
        self.assertEqual(self.ask("codexOther"), "")

    def test_an_empty_quota_is_blocked_with_a_better_target(self) -> None:
        self.learn()
        self.limits(account("codex", "codex", 100, 0), account("antigravity", "antigravity", 100, 70))
        out = json.loads(self.ask("codex"))["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn('"model": "gemini-fast"', out["permissionDecisionReason"])
        self.assertEqual(self.ask("codex", environmentId="env-2"), "")

    def test_an_empty_quota_is_blocked_before_any_research(self) -> None:
        self.limits(account("codex", "codex", 100, 0), account("antigravity", "antigravity", 100, 70))
        self.assertIn("antigravity (70% left)", self.ask("codex"))

    def test_low_quota_is_kept_for_hard_work(self) -> None:
        self.learn()
        self.limits(account("codex", "codex", 100, 14), account("antigravity", "antigravity", 100, 70))
        self.assertIn("keep it for hard work", self.ask("codex"))
        self.assertEqual(self.ask("codex", role="review"), "")

    def test_a_weak_choice_is_blocked(self) -> None:
        self.learn()
        self.assertIn("scores 0.60 for code work", self.ask("codex", options={"reasoningEffort": "low"}))

    def test_the_users_choice_gets_through_once_allowed(self) -> None:
        self.limits(account("codex", "codex", 100, 0))
        self.assertIn("deny", self.ask("codex"))
        self.run_it("allow", "codex", "gpt-mid")
        self.assertEqual(self.ask("codex"), "")
        self.assertIn("deny", self.ask("codex", model="gpt-other"))

    def test_every_agents_input_is_understood(self) -> None:
        self.limits(account("codex", "codex", 100, 0))
        args = {"task": "x", "target": {"providerInstanceId": "codex", "model": "m"}}
        events = {
            "grok": {"toolName": "t3-code__delegate_task", "toolInput": args},
            "wrapped": {"tool_name": "mcp__t3-code__tool_call", "tool_input": {"name": "delegate_task", "arguments": args}},
            "antigravity": {"toolCall": {"name": "mcp_t3-code_delegate_task", "args": args}},
            "antigravity lazy": {"toolCall": {"name": "call_mcp_tool", "args": {"ServerName": "t3-code", "ToolName": "delegate_task", "Arguments": args}}},
        }
        for name, event in events.items():
            out = json.loads(self.run_it("hook", stdin=json.dumps(event)))
            self.assertEqual("decision" in out, name.startswith("antigravity"), name)
        self.assertEqual(self.run_it("hook", stdin=json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})), "")

    def test_its_own_failure_never_blocks(self) -> None:
        self.assertEqual(self.run_it("hook", stdin="not json"), "")
        (self.dir / "limits.json").write_text("broken")
        self.assertEqual(self.ask("codex"), "")

    def test_install_is_repeatable_and_uninstall_leaves_other_hooks(self) -> None:
        settings = self.dir / ".claude" / "settings.json"
        settings.parent.mkdir()
        mine = {"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mine.sh"}]}]}}
        settings.write_text(json.dumps(mine))
        self.assertIn("would install", self.run_it("hooks", "install", "--agent", "claude", "--dry-run"))
        self.assertEqual(json.loads(settings.read_text()), mine)
        self.run_it("hooks", "install", "--agent", "claude")
        self.assertIn("no change", self.run_it("hooks", "install", "--agent", "claude"))
        self.assertEqual(len(json.loads(settings.read_text())["hooks"]["PreToolUse"]), 2)
        self.run_it("hooks", "uninstall", "--agent", "claude")
        self.assertEqual(json.loads(settings.read_text()), mine)
        for agent, path in (("codex", ".codex/hooks.json"), ("antigravity", ".gemini/config/hooks.json"), ("grok", ".grok/hooks/t3-cerebro.json")):
            self.run_it("hooks", "install", "--agent", agent)
            self.assertIn("cerebro.py", (self.dir / path).read_text())


if __name__ == "__main__":
    unittest.main()
