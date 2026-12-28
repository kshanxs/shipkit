"""check_layout.py on made-up pages: each kind of unevenness and each page-wide trap is named, and a page
without them is not."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_layout  # noqa: E402


def card(name: str, left: int, top: int, right: int, bottom: int, **extra) -> dict:
    return {"name": name, "l": left, "t": top, "r": right, "b": bottom, "last": bottom - 16, **extra}


def view(*boxes: dict, label: str = "/page", marks: list[dict] | None = None, width: int = 1360, **page) -> dict:
    return {"label": label, "width": width, "content": 1000, "boxes": list(boxes), "marks": marks or [], **page}


def phone(label: str = "/page @390", **page) -> dict:
    return view(label=label, **{"width": 390, "client": 390, "scroll": 390, "screen": 390, "touch": True, **page})


def text(name: str, w: int, lines: int = 1, px: float = 16) -> dict:
    return {"name": name[:40], "chars": len(name), "w": w, "h": lines * 24, "lines": lines, "px": px}


def control(name: str, w: int = 44, h: int = 44, what: str = "button", near: str = "") -> dict:
    return {"name": name, "what": what, "w": w, "h": h, "near": near}


LONG = "Payment reference 2026-12-22 for the spring term"


EVEN = view(card("A", 0, 0, 492, 300), card("B", 508, 0, 1000, 180), card("C", 508, 196, 1000, 300), card("D", 0, 316, 1000, 600))


class CheckLayout(unittest.TestCase):
    def kinds(self, *views: dict, gap: int | None = None) -> list[list[str]]:
        _, report = check_layout.judge(list(views), gap)
        return [[one["kind"] for one in item["found"]] for item in report]

    def test_two_columns_that_end_together_are_even(self) -> None:
        self.assertEqual(self.kinds(EVEN), [[]])

    def test_a_short_card_leaves_a_hole_only_when_nothing_fills_it(self) -> None:
        tall, short = card("Tall", 0, 0, 492, 500), card("Short", 508, 0, 1000, 200)
        self.assertEqual(self.kinds(view(tall, short)), [["hole"]])
        text = {"l": 508, "t": 216, "r": 1000, "b": 500}
        self.assertEqual(self.kinds(view(tall, short, marks=[text])), [[]])

    def test_a_card_stretched_past_its_content_is_blank(self) -> None:
        other = card("Chart", 0, 0, 492, 400)
        self.assertEqual(self.kinds(view(other, card("Alerts", 508, 0, 1000, 400, last=180))), [["blank"]])
        for reason in ("scrolls", "centred"):
            self.assertEqual(self.kinds(view(other, card("Alerts", 508, 0, 1000, 400, last=180, **{reason: True}))), [[]], reason)

    def test_gaps_are_judged_across_pages_so_a_page_cannot_vouch_for_itself(self) -> None:
        wide = view(card("A", 0, 0, 1000, 200), card("B", 0, 224, 1000, 400), card("C", 0, 424, 1000, 600), label="/other")
        self.assertEqual(self.kinds(wide), [[]])
        self.assertEqual(self.kinds(EVEN, wide), [[], ["gap", "gap"]])
        self.assertEqual(self.kinds(wide, gap=16), [["gap", "gap"]])

    def test_a_heading_between_two_cards_is_not_an_odd_gap(self) -> None:
        heading = {"l": 0, "t": 212, "r": 200, "b": 232}
        cards = [card("A", 0, 0, 1000, 200), card("B", 0, 240, 1000, 400)]
        self.assertEqual(self.kinds(view(*cards, marks=[heading]), gap=16), [[]])
        self.assertEqual(self.kinds(view(*cards), gap=16), [["gap"]])

    def test_the_line_between_columns_moves(self) -> None:
        rows = [card("A", 0, 0, 492, 200), card("B", 508, 0, 1000, 200), card("C", 0, 216, 492, 400), card("D", 508, 216, 1000, 400)]
        self.assertEqual(self.kinds(view(*rows)), [[]])
        moved = [card("E", 0, 416, 650, 600), card("F", 666, 416, 1000, 600)]
        self.assertEqual(self.kinds(view(*rows, *moved)), [["split"]])
        three = [card("G", 0, 416, 322, 600), card("H", 338, 416, 660, 600), card("I", 676, 416, 1000, 600)]
        self.assertEqual(self.kinds(view(*rows, *three)), [[]])

    def test_something_drawn_outside_its_card(self) -> None:
        self.assertEqual(self.kinds(view(card("Chart", 0, 0, 1000, 200, spill=80))), [["spill"]])

    def test_gaps_are_judged_per_width_so_a_phone_may_use_its_own(self) -> None:
        desk = view(card("A", 0, 0, 1000, 200), card("B", 0, 216, 1000, 400), card("C", 0, 416, 1000, 600))
        small = phone(boxes=[])
        small["boxes"] = [card("A", 0, 0, 358, 200), card("B", 0, 212, 358, 400), card("C", 0, 412, 358, 600)]
        self.assertEqual(self.kinds(desk, small), [[], []])
        self.assertEqual(self.kinds(desk, small, gap=16), [[], ["gap", "gap"]])

    def test_long_text_squeezed_into_a_narrow_box_one_letter_a_line(self) -> None:
        self.assertEqual(self.kinds(phone(texts=[text(LONG, w=0, lines=48)])), [["squeeze"]])
        for fine in (text(LONG, w=120, lines=8), text(LONG, w=90, lines=3), text("Paid on 2026-12-22", w=40, lines=6)):
            self.assertEqual(self.kinds(phone(texts=[fine])), [[]], fine)

    def test_a_page_wider_than_the_window_names_what_sticks_out(self) -> None:
        past = [{"name": 'pre "/srv/app/data/a-long-file-name.json"', "r": 412}]
        _, report = check_layout.judge([phone(scroll=412, past=past)])
        self.assertEqual([one["kind"] for one in report[0]["found"]], ["wide"])
        self.assertIn("412 px wide in a 390 px window", report[0]["found"][0]["note"])
        self.assertIn("a-long-file-name.json", report[0]["found"][0]["note"])
        self.assertEqual(self.kinds(phone(scroll=391)), [[]])
        # A phone browser zooms out to show what overflows: the window grows, the layout does not.
        self.assertEqual(self.kinds(phone(scroll=536, width=536)), [["wide"]])

    def test_a_phone_page_without_a_viewport_tag_is_laid_out_wide(self) -> None:
        zoomed = phone()
        zoomed.update(width=980, client=980, scroll=980)
        self.assertEqual(self.kinds(zoomed), [["wide"]])
        self.assertEqual(self.kinds(view(client=1345, scroll=1345, screen=1920, touch=False)), [[]])

    def test_small_tap_targets_count_on_touch_screens_only(self) -> None:
        small = [control("Close", 32, 32), control("Edit", 32, 32), control("Delete", 32, 32), control("More", 24, 24)]
        _, report = check_layout.judge([phone(controls=small)])
        self.assertEqual([one["kind"] for one in report[0]["found"]], ["tap", "tap"])
        self.assertIn('32 x 32 px', report[0]["found"][0]["note"])
        self.assertIn('"Close", "Edit", "Delete"', report[0]["found"][0]["note"])
        self.assertEqual(self.kinds(view(controls=small, touch=False)), [[]])
        self.assertEqual(self.kinds(phone(controls=[control("Save", 40, 40), control("Terms", 120, 44)])), [[]])

    def test_a_control_with_no_name_is_named_by_where_it_is(self) -> None:
        bare = [control("", what="button.icon", near="Edit invoice"), control("", what="button.icon", near="Edit invoice")]
        _, report = check_layout.judge([view(controls=bare)])
        self.assertEqual([one["kind"] for one in report[0]["found"]], ["unnamed"])
        self.assertIn("button.icon", report[0]["found"][0]["note"])
        self.assertIn("Edit invoice", report[0]["found"][0]["note"])
        self.assertEqual(self.kinds(view(controls=[control("Close")])), [[]])

    def test_tiny_text_counts_on_a_phone_only(self) -> None:
        texts = [text("Synced 2 min ago", w=200, px=11), text("Paid", w=40, px=12), text("Total", w=60, px=13)]
        self.assertEqual(self.kinds(phone(texts=texts)), [["tiny", "tiny"]])
        self.assertEqual(self.kinds(view(texts=texts)), [[]])

    def test_the_page_wide_checks_run_on_a_page_with_no_cards(self) -> None:
        bare = phone(scroll=500, texts=[text(LONG, w=0, lines=48)], controls=[control("", 24, 24)])
        self.assertEqual(sorted(self.kinds(bare)[0]), ["squeeze", "tap", "unnamed", "wide"])

    def test_the_same_finding_on_several_views_is_reported_once(self) -> None:
        header = [control("", what="button.menu", near="Acme")]
        views = [view(controls=header, label="/a"), view(controls=header, label="/b"), view(controls=header, label="/c")]
        _, report = check_layout.judge(views)
        self.assertEqual([len(one["found"]) for one in report], [1, 0, 0])
        self.assertEqual(report[0]["found"][0]["also"], ["/b", "/c"])
        code, out, _ = self.run_main(json.dumps(views))
        self.assertEqual(code, 1)
        self.assertIn("(also on /b, /c)", out)
        self.assertIn("1 findings in 1 of 3 views", out)

    def run_main(self, text: str, *args: str) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "views.json"
            path.write_text(text, encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = check_layout.main([str(path), *args])
        return code, out.getvalue(), err.getvalue()

    def test_controls_clipped_inside_a_sideways_scroller_on_desktop(self) -> None:
        clipped = [
            {"scroller": "div.overflow-x-auto", "name": "Edit", "what": "button", "r": 1220, "edge": 1100},
            {"scroller": "div.overflow-x-auto", "name": "Edit", "what": "button", "r": 1220, "edge": 1100},
            {"scroller": "div.overflow-x-auto", "name": "Row menu", "what": "button", "r": 1290, "edge": 1100},
        ]
        _, report = check_layout.judge([view(hiddenActions=clipped)])
        self.assertEqual([one["kind"] for one in report[0]["found"]], ["hidden-action"])
        note = report[0]["found"][0]["note"]
        self.assertIn("3 control(s) up to 190 px past the right edge of div.overflow-x-auto", note)
        self.assertIn('"Edit" (2)', note)
        self.assertIn('"Row menu"', note)
        self.assertEqual(self.kinds(phone(hiddenActions=clipped)), [[]])

    def test_the_command_reads_a_list_or_lines_and_its_exit_code_says_which(self) -> None:
        uneven = view(card("Tall", 0, 0, 492, 500), card("Short", 508, 0, 1000, 200), label="/fees")
        self.assertEqual(self.run_main(json.dumps([EVEN]))[0], 0)
        code, out, _ = self.run_main("\n".join(json.dumps(one) for one in (EVEN, uneven)))
        self.assertEqual(code, 1)
        self.assertIn('/fees\n  hole          492 x 300 px under "Short"', out)
        self.assertIn("1 findings in 1 of 2 views", out)
        code, out, _ = self.run_main(json.dumps(uneven), "--json")
        self.assertEqual((code, json.loads(out)["total"]), (1, 1))

    def test_a_page_with_no_cards_is_named_not_passed_over(self) -> None:
        code, out, _ = self.run_main(json.dumps([EVEN, view(label="/broken")]))
        self.assertEqual(code, 0)
        self.assertIn("no cards on: /broken", out)

    def test_what_is_not_a_view_is_refused(self) -> None:
        for text in ("[]", "{}", "not json", '[{"label": "/x"}]'):
            self.assertEqual(self.run_main(text)[0], 2, text)


if __name__ == "__main__":
    unittest.main()
