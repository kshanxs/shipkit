#!/usr/bin/env python3
"""
Find layout and phone bugs in what layout_probe.js read from a page (walk.cjs reads every page).

    check_layout.py views.json [more.json ...] [--gap 16] [--json]
    ... | check_layout.py -

Each file holds one view, a list of views, or one view a line. What it reports for each view:

  hole     empty page under a card that ends before its neighbour does
  blank    a card stretched well past its own content
  gap      a space between two cards that is not the usual one at that width (--gap, else the most
           common in the run, so give it every page at once: each page alone looks consistent with itself)
  split    two cards side by side that part at a different place from the rows above
  spill    a chart, table or image drawn outside its card
  wide          a page that scrolls sideways, or a phone page laid out wider than the screen
  hidden-action on desktop, a button, link or field clipped past the right edge of a sideways-scrolling box
  squeeze       20 or more characters in a box under 110 px wide, more than 3 lines tall
  unnamed       a button, link or field a screen reader announces with no name
  tap           on a touch screen or a phone, a control under 40 x 40 px
  tiny          on a phone, text under 13 px

The same finding on several views is reported once, with the other views named. Exit code: 0 nothing
found, 1 findings, 2 nothing usable to read. It judges measurements only: look at the pages too.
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
PHONE = 600  # narrower views are phones
TAP = 40  # px a side for a control on a touch screen
TINY = 13  # px
SQUEEZE_CHARS, SQUEEZE_WIDTH, SQUEEZE_LINES = 20, 110, 3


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


def listed(items: list[dict], field: str = "name", shown: int = 3) -> str:
    names = ", ".join(f'"{item[field]}"' for item in items[:shown])
    return names + (f" and {len(items) - shown} more" if len(items) > shown else "")


def grouped(kind: str, items: list[dict], key, head, field: str = "name") -> list[dict]:
    """One finding for each kind of thing (a size, a font size), not one for each of its copies."""
    groups: dict = {}
    for item in items:
        groups.setdefault(key(item), []).append(item)
    return [{"kind": kind, "note": f"{head(k, group)}: {listed(group, field)}"} for k, group in groups.items()]


def wide(view: dict) -> list[dict]:
    found = []
    client, scroll, screen = view.get("client", 0), view.get("scroll", 0), view.get("screen", 0)
    if client and scroll > client + 1:
        past = ", ".join(f'{p["name"]} to {p["r"]} px' for p in view.get("past", []))
        found.append({"kind": "wide", "note": f"page {scroll} px wide in a {client} px window" + (f"; past the edge: {past}" if past else "")})
    if view.get("touch") and screen and client > screen + 1:
        note = f'laid out {client} px wide on a {screen} px screen: no <meta name="viewport" content="width=device-width, initial-scale=1">'
        found.append({"kind": "wide", "note": note})
    return found


def hidden_actions(view: dict) -> list[dict]:
    if view.get("width", PHONE) < PHONE:
        return []
    clipped = view.get("hiddenActions", [])
    if not clipped:
        return []
    by_scroller: dict[str, list[dict]] = {}
    for item in clipped:
        by_scroller.setdefault(item.get("scroller", "container"), []).append(item)
    found = []
    for scroller, items in by_scroller.items():
        counts = Counter(item["name"] for item in items)
        parts = [f'"{name}" ({n})' if n > 1 else f'"{name}"' for name, n in list(counts.items())[:3]]
        more = f" and {len(counts) - 3} more" if len(counts) > 3 else ""
        worst = max(item["r"] - item["edge"] for item in items)
        found.append({
            "kind": "hidden-action",
            "note": f"{len(items)} control(s) up to {worst} px past the right edge of {scroller}: {', '.join(parts)}{more}",
        })
    return found


def squeezed(view: dict) -> list[dict]:
    texts = [t for t in view.get("texts", []) if t["chars"] >= SQUEEZE_CHARS and t["w"] < SQUEEZE_WIDTH and t["lines"] > SQUEEZE_LINES]
    return grouped("squeeze", texts, lambda t: t["w"], lambda w, group: f'text {w} px wide, up to {max(t["lines"] for t in group)} lines')


def unnamed(view: dict) -> list[dict]:
    bare = [c for c in view.get("controls", []) if not c["name"]]
    return grouped("unnamed", bare, lambda c: c["what"], lambda what, group: f"{len(group)} {what} with no name, near", field="near")


def taps(view: dict) -> list[dict]:
    if not view.get("touch") and view.get("width", PHONE) >= PHONE:
        return []
    small = [{**c, "name": c["name"] or c["what"]} for c in view.get("controls", []) if min(c["w"], c["h"]) < TAP]
    return grouped("tap", small, lambda c: (c["w"], c["h"]), lambda size, _: f"{size[0]} x {size[1]} px, under {TAP} x {TAP}")


def tiny(view: dict) -> list[dict]:
    if view.get("width", PHONE) >= PHONE:
        return []
    small = [t for t in view.get("texts", []) if t["px"] < TINY]
    return grouped("tiny", small, lambda t: t["px"], lambda px, _: f"{px:g} px text on a phone, under {TINY}")


def judge(views: list[dict], gap: int | None = None) -> tuple[dict[int, int | None], list[dict]]:
    """The gap used at each width, and the findings of each view."""
    between = [spaces(view) for view in views]
    counts: dict[int, Counter] = {}
    for view, one in zip(views, between, strict=True):
        counts.setdefault(view.get("width", 0), Counter()).update(space["px"] for space in one)
    gaps: dict[int, int | None] = {}
    for width, count in counts.items():
        common = count.most_common(1)
        gaps[width] = gap if gap is not None else (common[0][0] if common else None)
    report, first = [], {}
    for view, one in zip(views, between, strict=True):
        usual = gaps[view.get("width", 0)]
        odd = [{"kind": "gap", "note": f'{s["px"]} px, not {usual}, {s["note"]}'} for s in one if usual is not None and abs(s["px"] - usual) > 1]
        found = []
        for finding in [*holes(view), *blanks(view), *splits(view), *spills(view), *odd, *wide(view), *hidden_actions(view), *squeezed(view), *unnamed(view), *taps(view), *tiny(view)]:
            seen = first.setdefault((finding["kind"], finding["note"]), finding)
            if seen is finding:
                found.append(finding)
            else:
                seen.setdefault("also", []).append(view["label"])
        report.append({"label": view["label"], "found": found})
    return gaps, report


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
    gaps, report = judge(views, args.gap)
    total = sum(len(view["found"]) for view in report)
    # A page of cards that failed to load has none and would otherwise pass as even.
    empty = [view["label"] for view in views if not view["boxes"]]
    if args.json:
        print(json.dumps({"gap": gaps, "total": total, "no_cards": empty, "views": report}, indent=2))
        return 1 if total else 0
    for view in sorted(report, key=lambda one: -len(one["found"])):
        if view["found"]:
            print(view["label"])
            for one in view["found"]:
                also = one.get("also", [])
                more = f" and {len(also) - 3} more" if len(also) > 3 else ""
                print(f"  {one['kind']:<13} {one['note']}" + (f" (also on {', '.join(also[:3])}{more})" if also else ""))
    if empty:
        more = f" and {len(empty) - 5} more" if len(empty) > 5 else ""
        print(f"no cards on: {', '.join(empty[:5])}{more} (a page of cards that shows none did not load)")
    uneven = sum(1 for view in report if view["found"])
    known = {width: gap for width, gap in gaps.items() if gap is not None}
    if len(set(known.values())) > 1:
        usual = ", ".join(f"{gap} px at {width} px wide" for width, gap in sorted(known.items(), reverse=True))
    else:
        usual = f"{next(iter(known.values()))} px" if known else "unknown"
    print(f"{total} findings in {uneven} of {len(report)} views; usual gap {usual}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
