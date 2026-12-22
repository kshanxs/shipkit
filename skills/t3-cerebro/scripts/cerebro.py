#!/usr/bin/env python3
"""Pick the provider, model and effort for a T3 Code subagent, from quota, researched scores and your
own checked results. Standard library only. Needs the `t3` command.

    cerebro.py status                                  quota and cooldowns, without account names
    cerebro.py pick --task small|research|code|hard [--prefer cost|speed] [--not-family claude] [--json]
    cerebro.py missing <model-id> ...                  models with no card, or one older than 30 days
    cerebro.py learn --file cards.json [--replace-all] save researched scores (references/models.md)
    cerebro.py record --task code --result pass|fail --checked-by tests|review|user
                      (--thread <childThreadId> | --model <id>) [--effort high] [--minutes 12] [--tries 1]
    cerebro.py results                                 what your own runs show, per task, model and effort
    cerebro.py cooldown <instance> [--minutes 30]      a child hit a usage limit: skip that provider
    cerebro.py allow <instance> <model>                the user chose this one: let it through for 10 minutes
    cerebro.py hook                                    the PreToolUse hook (reads the call on stdin)
    cerebro.py hooks install|uninstall --agent claude|codex|antigravity|grok [--file PATH] [--dry-run]

Data lives in $SHIPKIT_CEREBRO_DIR, or $XDG_DATA_HOME/shipkit/cerebro (~/.local/share by default):
models.json (scores), outcomes.jsonl (results) and state.json (cooldowns and passes).
Exit 0 on success, 1 when nothing can be picked, 2 for bad input. `hook` always exits 0.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import shlex
import statistics
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

TASKS = ("small", "research", "code", "hard")
# How good a choice must be for the task, relative to the best researched model (1.0).
BAR = {"small": 0.50, "research": 0.65, "code": 0.75, "hard": 0.85}
ROLES = {"implementation": "code", "test": "code", "research": "research", "review": "hard", "design": "hard"}
EFFORT_OPTION = {"claudeAgent": "effort", "codex": "reasoningEffort", "cursor": "reasoningEffort", "antigravity": "thought_level"}
EXHAUSTED, LOW = 5, 20  # percent left
NEAR_RESET = 0.10  # a low window this close to its reset (share of its length) is not low
QUOTA_AGE = timedelta(minutes=60)
CARD_AGE = timedelta(days=30)
PRIOR_WEIGHT = 10  # researched score counts as this many checked results
MIN_TIMES = 3  # timed results before a model's speed counts
RANK = {"available": 0, "low": 1, "unknown": 2}


class Problem(Exception):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


def parse_time(value: object) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


# ── Files ────────────────────────────────────────────────────────────────────


def data_dir() -> Path:
    if os.environ.get("SHIPKIT_CEREBRO_DIR"):
        return Path(os.environ["SHIPKIT_CEREBRO_DIR"])
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "shipkit" / "cerebro"


def read_json(path: Path) -> dict:
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise Problem(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise Problem(f"{path} is not a JSON object")
    return data


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(json.dumps(data, indent=2) + "\n")
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


@contextmanager
def locked():
    """Agents run side by side: one writer at a time."""
    data_dir().mkdir(parents=True, exist_ok=True)
    with open(data_dir() / ".lock", "w", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def read_outcomes() -> list[dict]:
    path = data_dir() / "outcomes.jsonl"
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line cut short by a crash loses one result, not all of them
        if isinstance(row, dict):
            rows.append(row)
    return rows


def t3_json(*args: str) -> dict:
    command = [os.environ.get("SHIPKIT_T3", "t3"), *args]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=15)
        data = json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError) as error:
        raise Problem(f"`t3 {args[0]} {args[1]}` failed: {type(error).__name__}") from error
    if not isinstance(data, dict):
        raise Problem(f"`t3 {args[0]} {args[1]}` failed (exit {done.returncode})")
    return data


# ── Quota ────────────────────────────────────────────────────────────────────


def judge_account(account: dict, at: datetime) -> dict:
    """One account's state: its tightest window decides, never the session window alone."""
    limits = account.get("limits") or {}
    checked = parse_time(limits.get("checkedAt"))
    out = {"status": "unknown", "left": None, "window": None, "resets": None}
    low = False
    for window in limits.get("windows") or []:
        left, resets = window.get("remainingPercent"), parse_time(window.get("resetsAt"))
        if not isinstance(left, (int, float)) or (resets and resets <= at):
            continue  # no number, or the window restarted after this reading
        if out["left"] is None or left < out["left"]:
            out.update(left=left, window=window.get("kind"), resets=resets.isoformat() if resets else None)
        minutes = window.get("windowDurationMins")
        near = bool(resets and minutes and (resets - at).total_seconds() / 60 <= minutes * NEAR_RESET)
        low = low or (left <= LOW and not near)
    if out["left"] is None:
        return out
    if out["left"] <= EXHAUSTED:
        out["status"] = "exhausted"  # true until the reset, however old the reading
    elif checked and at - checked <= QUOTA_AGE:
        out["status"] = "low" if low else "available"
    return out


def quota(limits: dict, state: dict, at: datetime) -> dict[str, dict]:
    """Provider instance -> state. An account id is `<environment>:<instance>`; any longer form is an
    account behind a shared source, so it counts for the driver's default instance."""
    groups: dict[str, list[dict]] = {}
    drivers: dict[str, str] = {}
    for account in limits.get("accounts") or []:
        driver = str(account.get("driver") or "")
        rest = str(account.get("id") or "").partition(":")[2]
        name = rest if rest and ":" not in rest and "@" not in rest else driver
        if name:
            groups.setdefault(name, []).append(judge_account(account, at))
            drivers[name] = driver
    order = {"available": 0, "low": 1, "unknown": 2, "exhausted": 3}
    out = {}
    for name, accounts in groups.items():
        best = min(accounts, key=lambda a: (order[a["status"]], -(a["left"] or 0)))
        usable = sum(a["status"] != "exhausted" for a in accounts)
        out[name] = {**best, "driver": drivers[name], "accounts": len(accounts), "usable": usable}
    for name, until in (state.get("cooldowns") or {}).items():
        ends = parse_time(until)
        if ends and ends > at:
            base = out.get(name, {"driver": "", "left": None, "accounts": 0, "usable": 0})
            out[name] = {**base, "status": "exhausted", "window": "cooldown", "resets": ends.isoformat()}
    return out


def local_environment(limits: dict) -> str | None:
    for account in limits.get("accounts") or []:
        return str(account.get("id") or "").partition(":")[0] or None
    return None


# ── Choosing ─────────────────────────────────────────────────────────────────


def tally(outcomes: list[dict]) -> dict[tuple, dict]:
    """(task, model, effort) -> passes, runs and minutes. A pass on try 3 is two fails and a pass."""
    out: dict[tuple, dict] = {}
    for row in outcomes:
        key = (row.get("task"), row.get("model"), row.get("effort"))
        entry = out.setdefault(key, {"passes": 0, "runs": 0, "minutes": []})
        passed = row.get("result") == "pass"
        tries = row.get("tries") if isinstance(row.get("tries"), int) else 1
        entry["passes"] += passed
        entry["runs"] += max(1, tries)
        if passed and isinstance(row.get("minutes"), (int, float)):
            entry["minutes"].append(row["minutes"])
    return out


def estimate(task: str, model: str, effort: str, cards: dict, tallies: dict) -> float | None:
    """Researched score relative to the best model, moved by checked results as they add up."""
    models = cards.get("models") or {}
    score = ((models.get(model) or {}).get("levels") or {}).get(effort, {}).get(task)
    if score is None:
        return None
    top = max(level[task] for card in models.values() for level in card["levels"].values() if task in level)
    seen = tallies.get((task, model, effort), {"passes": 0, "runs": 0})
    return (score / top * PRIOR_WEIGHT + seen["passes"]) / (PRIOR_WEIGHT + seen["runs"])


def family(model: str) -> str:
    return model.rsplit("/", 1)[-1].partition("-")[0].lower()


def rank(task: str, quotas: dict, cards: dict, outcomes: list[dict], prefer: str = "cost", not_family: str = "") -> list[dict]:
    """Usable choices, best first: good enough, then quota, then cost (or time), then the quota left."""
    tallies = tally(outcomes)
    choices = []
    for name, state in quotas.items():
        if state["status"] == "exhausted":
            continue
        for model, card in (cards.get("models") or {}).items():
            if state["driver"] not in card["drivers"] or (not_family and family(model) == not_family.lower()):
                continue
            for effort, level in card["levels"].items():
                score = estimate(task, model, effort, cards, tallies)
                if score is None:
                    continue
                minutes = tallies.get((task, model, effort), {}).get("minutes", [])
                option = EFFORT_OPTION.get(state["driver"])
                target = {"providerInstanceId": name, "model": model}
                if option and effort != "default":
                    target["options"] = {option: effort}
                choices.append({
                    "target": target, "effort": effort, "score": round(score, 3), "good_enough": score >= BAR[task],
                    "cost": level["cost"], "minutes": statistics.median(minutes) if len(minutes) >= MIN_TIMES else None,
                    "quota": state["status"], "left": state["left"], "window": state["window"], "resets": state["resets"],
                })  # fmt: skip
    known = [c["minutes"] for c in choices if c["minutes"] is not None]
    typical = statistics.median(known) if known else 0  # an untimed model is neither fast nor slow

    def order(c: dict) -> tuple:
        # Costs within about 1.5x count as equal, so speed decides between near neighbours.
        cost = round(math.log(c["cost"], 1.5))
        time = c["minutes"] if c["minutes"] is not None else typical
        value = (time, cost) if prefer == "speed" else (cost, time)
        if not c["good_enough"]:
            return (1, -c["score"], RANK[c["quota"]], *value)
        return (0, RANK[c["quota"]], *value, -(c["left"] or 0), -c["score"])

    return sorted(choices, key=order)


def describe(choice: dict) -> str:
    target = choice["target"]
    left = "quota unknown" if choice["left"] is None else f"{choice['left']:g}% {choice['window']} left"
    time = "" if choice["minutes"] is None else f", about {choice['minutes']:g} min"
    weak = "" if choice["good_enough"] else ", below the bar for this task"
    return f"{target['providerInstanceId']}/{target['model']} at {choice['effort']} ({left}, score {choice['score']:.2f}{time}{weak})"


# ── The hook ─────────────────────────────────────────────────────────────────


def delegate_arguments(event: dict) -> tuple[str, dict] | None:
    """(reply format, delegate_task arguments), from any supported agent's PreToolUse input."""
    if isinstance(event.get("toolCall"), dict):  # Antigravity
        style, name, args = "antigravity", event["toolCall"].get("name"), event["toolCall"].get("args")
    else:  # Claude Code and Codex use snake_case, Grok Build camelCase
        style = "claude"
        name = event.get("tool_name") or event.get("toolName")
        args = event.get("tool_input") if "tool_input" in event else event.get("toolInput")
    name, args = str(name or ""), args if isinstance(args, dict) else {}
    # A tool loaded late is called through a wrapper that carries the real name and arguments.
    if name == "call_mcp_tool":
        name, args = str(args.get("ToolName") or ""), args.get("Arguments")
    if name.endswith("tool_call") and isinstance(args, dict):
        name, args = str(args.get("name") or ""), args.get("arguments")
    if isinstance(args, str):
        args = json.loads(args)
    if not name.endswith("delegate_task") or not isinstance(args, dict):
        return None
    return style, args


def objection(args: dict, limits: dict, state: dict, cards: dict, outcomes: list[dict], at: datetime) -> str | None:
    """Why this delegation should not run as asked, or None."""
    target = args.get("target") if isinstance(args.get("target"), dict) else {}
    name, model = target.get("providerInstanceId"), str(target.get("model") or "")
    if not name:
        return None  # inherits the parent's provider, which is running now
    environment = target.get("environmentId")
    if environment and environment != local_environment(limits):
        return None  # another machine's quota is not visible here
    for item in state.get("passes") or []:
        ends = parse_time(item.get("until"))
        if ends and ends > at and item.get("instance") == name and item.get("model") in (model, "*"):
            return None
    quotas = quota(limits, state, at)
    mine = quotas.get(name)
    task = ROLES.get(str(args.get("role") or ""))
    better = [c for c in rank(task or "code", quotas, cards, outcomes) if c["good_enough"] and c["quota"] == "available"]
    better = [c for c in better if c["target"]["providerInstanceId"] != name or c["target"]["model"] != model]
    reason = None
    if mine and mine["status"] == "exhausted":
        until = f" until {mine['resets']}" if mine["resets"] else ""
        cause = "is cooling down after a usage limit" if mine["window"] == "cooldown" else f"has {mine['left']:g}% of its {mine['window']} quota left"
        reason = f"{name} {cause}{until}."
        better = [c for c in better if c["target"]["providerInstanceId"] != name]
    elif task and task != "hard" and mine and mine["status"] == "low" and better:
        reason = f"{name} has only {mine['left']:g}% of its {mine['window']} quota left; keep it for hard work."
        better = [c for c in better if c["target"]["providerInstanceId"] != name]
    elif task and better:
        levels = ((cards.get("models") or {}).get(model) or {}).get("levels") or {}
        options = target.get("options") if isinstance(target.get("options"), dict) else {}
        effort = next((v for v in options.values() if v in levels), None)
        score = estimate(task, model, effort, cards, tally(outcomes)) if effort else None
        if score is not None and score < BAR[task]:
            reason = f"{model} at {effort} scores {score:.2f} for {task} work; the bar is {BAR[task]:.2f}."
    if not reason:
        return None
    if better:
        reason += f" Better: {describe(better[0])}, target {json.dumps(better[0]['target'])}."
    else:
        others = [f"{n} ({q['left']:g}% left)" for n, q in quotas.items() if q["status"] == "available" and n != name]
        reason += f" Providers with quota: {', '.join(others)}." if others else " No other provider has known quota: tell the user."
    script = shlex.quote(str(Path(__file__).resolve()))
    return (
        f"t3-cerebro: {reason} If the user named this provider or model, do not switch: tell them, and if they still want it run "
        f"`python3 {script} allow {shlex.quote(str(name))} {shlex.quote(model or '*')}` and delegate again."
    )


def cmd_hook() -> int:
    """Blocks a poor choice. Any problem of its own lets the call through: it must never stop work."""
    try:
        found = delegate_arguments(json.load(sys.stdin))
        if not found:
            return 0
        style, args = found
        limits = t3_json("usage", "limits")
        reason = objection(args, limits, read_json(data_dir() / "state.json"), read_json(data_dir() / "models.json"), read_outcomes(), now())
    except Exception as error:  # noqa: BLE001
        print(f"t3-cerebro: not checked ({type(error).__name__})", file=sys.stderr)
        return 0
    if reason and style == "antigravity":
        print(json.dumps({"decision": "deny", "reason": reason}))
    elif reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    return 0


def hook_file(agent: str) -> Path:
    home = Path.home()
    return {
        "claude": Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude") / "settings.json",
        "codex": Path(os.environ.get("CODEX_HOME") or home / ".codex") / "hooks.json",
        "antigravity": home / ".gemini" / "config" / "hooks.json",
        "grok": home / ".grok" / "hooks" / "t3-cerebro.json",
    }[agent]


def cmd_hooks(args: argparse.Namespace) -> int:
    path = Path(args.file).expanduser() if args.file else hook_file(args.agent)
    data = read_json(path)
    before = json.dumps(data)
    command = f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))} hook"
    entry = {"matcher": ".*(delegate_task|tool_call|call_mcp_tool)", "hooks": [{"type": "command", "command": command, "timeout": 20}]}
    if args.agent == "antigravity":
        data.pop("t3-cerebro", None)
        if args.action == "install":
            data["t3-cerebro"] = {"PreToolUse": [entry]}
    else:
        events = data.setdefault("hooks", {})
        kept = []
        for old in events.get("PreToolUse", []):
            left = [h for h in old.get("hooks", []) if "cerebro.py" not in str(h.get("command", ""))]
            if left:
                kept.append({**old, "hooks": left})
        if args.action == "install":
            kept.append(entry)
        if kept:
            events["PreToolUse"] = kept
        else:
            events.pop("PreToolUse", None)
        if not events:
            del data["hooks"]
    if json.dumps(data) == before:
        print(f"no change: {path}")
        return 0
    if args.dry_run:
        print(f"would {args.action} the hook in {path}")
        return 0
    write_json(path, data)
    print(f"{args.action}ed the hook in {path}")
    if args.action == "install" and args.agent == "codex":
        print("Codex skips a new hook until you trust it: open Codex, run /hooks and approve it.")
    return 0


# ── Commands ─────────────────────────────────────────────────────────────────


def cmd_status(args: argparse.Namespace) -> int:
    quotas = quota(t3_json("usage", "limits"), read_json(data_dir() / "state.json"), now())
    if args.json:
        print(json.dumps(quotas, indent=2))
        return 0
    for name, q in sorted(quotas.items()):
        left = "no reading" if q["left"] is None else f"{q['left']:g}% {q['window']} left"
        pool = f", {q['usable']} of {q['accounts']} accounts usable" if q["accounts"] > 1 else ""
        print(f"{name:<16} {q['status']:<10} {left}{pool}{', resets ' + q['resets'] if q['resets'] else ''}")
    return 0


def cmd_pick(args: argparse.Namespace) -> int:
    quotas = quota(t3_json("usage", "limits"), read_json(data_dir() / "state.json"), now())
    cards = read_json(data_dir() / "models.json")
    if not cards.get("models"):
        raise Problem("no researched models yet: run `missing` with the model ids from orchestrator_capabilities, then `learn`")
    choices = rank(args.task, quotas, cards, read_outcomes(), args.prefer, args.not_family)
    if args.json:
        print(json.dumps({"task": args.task, "pick": choices[0] if choices else None, "next": choices[1:4]}, indent=2))
    elif choices:
        print(f"pick: {describe(choices[0])}\ntarget: {json.dumps(choices[0]['target'])}")
        for choice in choices[1:4]:
            print(f"next: {describe(choice)}")
    if not choices:
        print("cerebro.py: no researched model has a provider with quota; see `status`", file=sys.stderr)
        return 1
    return 0


def cmd_missing(args: argparse.Namespace) -> int:
    models = read_json(data_dir() / "models.json").get("models") or {}
    for model in args.models:
        researched = parse_time((models.get(model) or {}).get("researched"))
        if not researched or now() - researched > CARD_AGE:
            print(model)
    return 0


def check_card(model: str, card: object) -> None:
    if not isinstance(card, dict):
        raise Problem(f"{model}: not an object")
    if not isinstance(card.get("drivers"), list) or not card["drivers"]:
        raise Problem(f"{model}: `drivers` must list at least one driverKind")
    if not isinstance(card.get("sources"), list) or not card["sources"]:
        raise Problem(f"{model}: `sources` must say where the scores come from")
    if not isinstance(card.get("levels"), dict) or not card["levels"]:
        raise Problem(f"{model}: `levels` must hold at least one effort level")
    for effort, level in card["levels"].items():
        for key in ("cost", *TASKS):
            value = level.get(key) if isinstance(level, dict) else None
            if key in TASKS and value is None:
                continue  # not researched for this task
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise Problem(f"{model} at {effort}: `{key}` must be a number above 0")


def cmd_learn(args: argparse.Namespace) -> int:
    new = read_json(Path(args.file))
    if not new.get("index") or not isinstance(new.get("models"), dict) or not new["models"]:
        raise Problem("the file needs `index` (the scale the scores use) and `models`")
    for model, card in new["models"].items():
        check_card(model, card)
        card["researched"] = now().date().isoformat()
    with locked():
        path = data_dir() / "models.json"
        old = {} if args.replace_all else read_json(path)
        if old.get("index") and old["index"] != new["index"]:
            raise Problem(f"saved scores use {old['index']!r}, these use {new['index']!r}; scales do not mix. Research every model again and pass --replace-all")
        write_json(path, {"index": new["index"], "models": {**(old.get("models") or {}), **new["models"]}})
    print(f"saved {len(new['models'])} model(s) in {path}")
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    row = {"at": now().isoformat(timespec="seconds"), "task": args.task, "model": args.model, "effort": args.effort,
           "result": args.result, "checked_by": args.checked_by, "tries": args.tries, "minutes": args.minutes}  # fmt: skip
    if args.thread:
        thread = t3_json("thread", "show", args.thread, "--json", "--messages", "1").get("thread") or {}
        row["model"] = args.model or thread.get("model")
        row["instance"] = thread.get("providerInstanceId")
        started, ended = parse_time(thread.get("createdAt")), parse_time(thread.get("updatedAt"))
        # A second run means the thread also sat waiting for a message: its clock is not work time.
        if args.minutes is None and thread.get("runCount") == 1 and thread.get("status") == "completed" and started and ended:
            row["minutes"] = round((ended - started).total_seconds() / 60, 1)
    if not row["model"]:
        raise Problem("name the model with --model, or pass --thread")
    with locked(), open(data_dir() / "outcomes.jsonl", "a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")
    time = "no time" if row["minutes"] is None else f"{row['minutes']:g} min"
    print(f"recorded: {row['task']} {row['result']} for {row['model']} at {row['effort']}, {time}")
    return 0


def cmd_results(_: argparse.Namespace) -> int:
    for (task, model, effort), entry in sorted(tally(read_outcomes()).items(), key=str):
        time = f", median {statistics.median(entry['minutes']):g} min" if entry["minutes"] else ""
        print(f"{task:<9} {model} at {effort}: {entry['passes']} of {entry['runs']} tries passed{time}")
    return 0


def cmd_state(args: argparse.Namespace) -> int:
    until = (now() + timedelta(minutes=args.minutes)).isoformat(timespec="seconds")
    with locked():
        path = data_dir() / "state.json"
        state = read_json(path)
        if args.command == "cooldown":
            state.setdefault("cooldowns", {})[args.instance] = until
        else:
            live = [p for p in state.get("passes", []) if (parse_time(p.get("until")) or now()) > now()]
            state["passes"] = [*live, {"instance": args.instance, "model": args.model, "until": until}]
        write_json(path, state)
    print(f"{args.command}: {args.instance} until {until}")
    return 0


def positive(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be above 0")
    return number


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="cerebro.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("status")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("pick")
    p.add_argument("--task", choices=TASKS, required=True)
    p.add_argument("--prefer", choices=("cost", "speed"), default="cost")
    p.add_argument("--not-family", default="")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("missing")
    p.add_argument("models", nargs="+")
    p = sub.add_parser("learn")
    p.add_argument("--file", required=True)
    p.add_argument("--replace-all", action="store_true")
    p = sub.add_parser("record")
    p.add_argument("--task", choices=TASKS, required=True)
    p.add_argument("--result", choices=("pass", "fail"), required=True)
    p.add_argument("--checked-by", choices=("tests", "review", "user"), required=True)
    p.add_argument("--thread")
    p.add_argument("--model")
    p.add_argument("--effort", default="default")
    p.add_argument("--minutes", type=positive)
    p.add_argument("--tries", type=int, choices=range(1, 11), default=1, metavar="1-10")
    sub.add_parser("results")
    p = sub.add_parser("cooldown")
    p.add_argument("instance")
    p.add_argument("--minutes", type=positive, default=30)
    p = sub.add_parser("allow")
    p.add_argument("instance")
    p.add_argument("model")
    p.set_defaults(minutes=10)
    sub.add_parser("hook")
    p = sub.add_parser("hooks")
    p.add_argument("action", choices=("install", "uninstall"))
    p.add_argument("--agent", choices=("claude", "codex", "antigravity", "grok"), required=True)
    p.add_argument("--file")
    p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "hook":
        return cmd_hook()
    commands = {"status": cmd_status, "pick": cmd_pick, "missing": cmd_missing, "learn": cmd_learn, "record": cmd_record,
                "results": cmd_results, "cooldown": cmd_state, "allow": cmd_state, "hooks": cmd_hooks}  # fmt: skip
    try:
        return commands[args.command](args)
    except (Problem, OSError) as error:
        print(f"cerebro.py: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
