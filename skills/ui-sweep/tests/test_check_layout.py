"""check_layout.py on made-up pages: each kind of unevenness is named, and an even page is not."""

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


def view(*boxes: dict, label: str = "/page", marks: list[dict] | None = None) -> dict:
    return {"label": label, "width": 1360, "content": 1000, "boxes": list(boxes), "marks": marks or []}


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

    def run_main(self, text: str, *args: str) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "views.json"
            path.write_text(text, encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = check_layout.main([str(path), *args])
        return code, out.getvalue(), err.getvalue()

    def test_the_command_reads_a_list_or_lines_and_its_exit_code_says_which(self) -> None:
        uneven = view(card("Tall", 0, 0, 492, 500), card("Short", 508, 0, 1000, 200), label="/fees")
        self.assertEqual(self.run_main(json.dumps([EVEN]))[0], 0)
        code, out, _ = self.run_main("\n".join(json.dumps(one) for one in (EVEN, uneven)))
        self.assertEqual(code, 1)
        self.assertIn('/fees\n  hole   492 x 300 px under "Short"', out)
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
