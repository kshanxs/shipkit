#!/usr/bin/env python3
"""
Find uneven card layouts in what layout_probe.js read from a page.

    check_layout.py views.json [more.json ...] [--gap 16] [--json]
    ... | check_layout.py -

Each file holds one view, a list of views, or one view a line. What it reports for each view:

  hole     empty page under a card that ends before its neighbour does
  blank    a card stretched well past its own content
  gap      a space between two cards that is not the usual one (--gap, else the most common in the run,
           so give it every page at once: each page alone looks consistent with itself)
  split    two cards side by side that part at a different place from the rows above
  spill    a chart, table or image drawn outside its card

Exit code: 0 even, 1 uneven, 2 nothing usable to read. It judges measurements only: look at the pages too.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

HOLE = 40  # px of empty page before it reads as a hole
BLANK = 72  # px of empty card, and at least this share of the card's height
BLANK_SHARE = 0.22
FAR = 41  # two cards further apart than this are separate groups, not neighbours
COLUMN = 240  # narrower cards are tiles, whose rows may split anywhere
TALL = 130


def across(a: dict, b: dict) -> int:
    return min(a["r"], b["r"]) - max(a["l"], b["l"])


def down(a: dict, b: dict) -> int:
    return min(a["b"], b["b"]) - max(a["t"], b["t"])


def holes(view: dict) -> list[dict]:
    boxes, marks = view["boxes"], view.get("marks", [])
    found = []
    for a in boxes:
        beside = [b for b in boxes if b is not a and across(a, b) < 2 and down(a, b) > 20 and b["b"] > a["b"] + 14]
        if not beside:
            continue
        under = [b["t"] for b in [*boxes, *marks] if b is not a and across(a, b) > 8 and b["t"] >= a["b"] - 1]
        height = min([max(b["b"] for b in beside), *under]) - a["b"]
        if height > HOLE:
            found.append({"kind": "hole", "note": f'{a["r"] - a["l"]} x {height} px under "{a["name"]}"'})
    return found


def blanks(view: dict) -> list[dict]:
    found = []
    for a in view["boxes"]:
        tall, blank = a["b"] - a["t"], a["b"] - a["last"]
        # A pane that scrolls may be short of rows, and centred content has its space on purpose.
        if tall < 140 or a.get("scrolls") or a.get("centred"):
            continue
        if blank > BLANK and blank > tall * BLANK_SHARE:
            found.append({"kind": "blank", "note": f'{blank} of {tall} px empty in "{a["name"]}"'})
    return found


def spaces(view: dict) -> list[dict]:
    """The space from each card to its next neighbour below and beside it, when nothing stands in it."""
    boxes, marks = view["boxes"], view.get("marks", [])
    found = []
    for a in boxes:
        below = min((b for b in boxes if across(a, b) > 20 and b["t"] >= a["b"] - 1), key=lambda b: b["t"], default=None)
        if below and not any(m["t"] >= a["b"] - 1 and m["b"] <= below["t"] + 1 and across(a, m) > 8 for m in marks):
            found.append({"px": below["t"] - a["b"], "note": f'under "{a["name"]}", above "{below["name"]}"'})
        right = min((b for b in boxes if down(a, b) > 20 and b["l"] >= a["r"] - 1), key=lambda b: b["l"], default=None)
        if right:
            found.append({"px": right["l"] - a["r"], "note": f'between "{a["name"]}" and "{right["name"]}"'})
    return [space for space in found if space["px"] < FAR]


def splits(view: dict) -> list[dict]:
    lines: dict[int, list[str]] = {}
    big = [b for b in view["boxes"] if b["r"] - b["l"] >= COLUMN and b["b"] - b["t"] >= TALL]
    for a in big:
        row = [b for b in view["boxes"] if down(a, b) > 40 and b["r"] - b["l"] >= COLUMN * 2 / 3]
        right = [b for b in big if down(a, b) > 40 and b["l"] >= a["r"] - 1]
        if len(row) == 2 and len(right) == 1:
            at = round((a["r"] + right[0]["l"]) / 2)
            near = next((line for line in lines if abs(line - at) <= 12), at)
            lines.setdefault(near, []).append(f'"{a["name"]}" and "{right[0]["name"]}"')
    usual = max(lines, key=lambda line: len(lines[line]), default=None)
    return [
        {"kind": "split", "note": f"at {line} px, other rows at {usual}: {rows[0]}"}
        for line, rows in lines.items()
        if line != usual
    ]


def spills(view: dict) -> list[dict]:
    return [
        {"kind": "spill", "note": f'{b["spill"]} px outside "{b["name"]}"'} for b in view["boxes"] if b.get("spill", 0) > 2
    ]


def judge(views: list[dict], gap: int | None = None) -> tuple[int | None, list[dict]]:
    """The gap used, and the findings of each view."""
    between = [spaces(view) for view in views]
    if gap is None:
        common = Counter(space["px"] for one in between for space in one).most_common(1)
        gap = common[0][0] if common else None
    report = []
    for view, one in zip(views, between, strict=True):
        odd = [
            {"kind": "gap", "note": f'{s["px"]} px, not {gap}, {s["note"]}'} for s in one if gap is not None and abs(s["px"] - gap) > 1
        ]
        report.append({"label": view["label"], "found": [*holes(view), *blanks(view), *splits(view), *spills(view), *odd]})
    return gap, report


def read(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    views = data if isinstance(data, list) else [data]
    for view in views:
        if not isinstance(view, dict) or not isinstance(view.get("boxes"), list) or "label" not in view:
            raise ValueError("not a view from layout_probe.js")
    return views


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", help="what layout_probe.js returned, as JSON; - for stdin")
    parser.add_argument("--gap", type=int, help="the project's one gap in px (default: the most common in the run)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    views: list[dict] = []
    for name in args.files:
        try:
            if name == "-":
                views += read(sys.stdin.read())
            else:
                with open(name, encoding="utf-8") as file:
                    views += read(file.read())
        except (OSError, ValueError) as error:
            print(f"{name}: {error}", file=sys.stderr)
            return 2
    if not views:
        print("no views to check", file=sys.stderr)
        return 2
    gap, report = judge(views, args.gap)
    total = sum(len(view["found"]) for view in report)
    # A page that failed to load has no cards and would otherwise pass as even.
    empty = [view["label"] for view in views if not view["boxes"]]
    if args.json:
        print(json.dumps({"gap": gap, "total": total, "no_cards": empty, "views": report}, indent=2))
        return 1 if total else 0
    for view in sorted(report, key=lambda one: -len(one["found"])):
        if view["found"]:
            print(view["label"])
            for one in view["found"]:
                print(f"  {one['kind']:<6} {one['note']}")
    if empty:
        print(f"no cards on: {', '.join(empty)} (did it load?)")
    uneven = sum(1 for view in report if view["found"])
    print(f"{total} findings in {uneven} of {len(report)} views; usual gap {gap if gap is not None else 'unknown'} px")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
