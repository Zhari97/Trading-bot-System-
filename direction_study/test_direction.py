"""Offline checks for historical data, fixed entry times and direction permutations."""
import io
import json
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from direction_study.benchmark import (DAY, DEFAULTS, HOURS, PRICE_DIGEST, START, END, STEP,
                                       Timeline, assess, expected_long, forward_moves, grouping,
                                       iso, load_prices, paired_plan, portfolio, shuffle_sides,
                                       weekly_check)
from direction_study.capture import JoinedArchive


def row(t, p, move):
    return {"timestamp_utc": iso(t), "pair": p, "moves_pct": {str(h): move for h in HOURS}}


def series():
    return [dict(ts=START+i*STEP, open=100, high=100.25, low=99.75, close=100, volume=10)
            for i in range(99)]


class DirectionTests(unittest.TestCase):
    def test_seek_across_zip_parts(self):
        pieces = {"a": b"abc", "b": b"de", "c": b"fghi"}
        def part(client, url, first, last):
            return pieces[url][first:last+1], len(pieces[url])
        with patch("direction_study.capture.chunk", side_effect=part):
            with io.BufferedReader(JoinedArchive(None, tuple(pieces)), buffer_size=3) as stream:
                self.assertEqual(stream.read(4), b"abcd")
                stream.seek(-4, 2)
                self.assertEqual(stream.read(), b"fghi")
                stream.seek(1)
                self.assertEqual(stream.read(7), b"bcdefgh")
                stream.seek(12)
                self.assertEqual(stream.read(1), b"")

    def test_changed_input_stops_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manifest.json").write_text(json.dumps({
                "prices_sha256": PRICE_DIGEST, "start": iso(START), "end_exclusive": iso(END)}))
            (root / "prices.json").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "Frozen price"):
                load_prices(root)

    def test_exact_horizon_and_no_forming_bar(self):
        bars = series()
        bars[1].update(open=999, high=999)
        bars[5].update(close=103, high=105)
        bars[17].update(close=98, low=97)
        bars[18].update(close=112, high=113)
        bars[97].update(close=104, high=104)
        t = iso(START+STEP+1)
        self.assertEqual(forward_moves(Timeline(bars), 0, t), {"1": 3, "4": -2, "24": 4})
        del bars[8]
        self.assertEqual(forward_moves(Timeline(bars), 0, t), {"1": 3, "4": None, "24": None})

    def test_matching_keeps_counts_and_times(self):
        rows = [row(START, "A", 1), row(START, "B", 1), row(START+STEP, "A", -1),
                row(START+32*DAY, "A", 1)]
        sides = ["LONG", "LONG", "SHORT", "SHORT"]
        groups = grouping(rows)
        self.assertEqual(expected_long(sides, groups), [.5, 1, .5, 0])
        seen = set()
        for seed in range(20):
            changed = shuffle_sides(sides, groups, random.Random(seed))
            self.assertEqual(changed, shuffle_sides(sides, groups, random.Random(seed)))
            for g in groups:
                self.assertEqual(Counter(changed[i] for i in g), Counter(sides[i] for i in g))
            seen.add(tuple(changed))
        self.assertEqual(len(seen), 2)
        self.assertEqual(sides, ["LONG", "LONG", "SHORT", "SHORT"])

    def test_flats_missing_and_expected_hit_rate(self):
        rows = [row(START+i*STEP, "A", m) for i, m in enumerate((1, -1, 0, None, 2))]
        sides = ["LONG", "SHORT", "LONG", "LONG", "LONG"]
        result = assess(rows, sides, expected_long(sides, grouping(rows)), 4)
        self.assertEqual((result["n"], result["flat"], result["incomplete"]), (3, 1, 1))
        self.assertEqual(result["correct"], 3)
        self.assertAlmostEqual(result["random_expected_pct"], 60)
        self.assertAlmostEqual(result["excess_pp"], 40)

    def test_all_markets_in_one_week_move_as_a_block(self):
        rows = [row(START, "A", 1), row(START+DAY, "B", -1)]
        result = weekly_check(rows, ["LONG", "LONG"], [.5, .5], draws=300)
        self.assertEqual(result["nonempty_blocks"], 1)
        self.assertEqual(result["excess_pp"]["p025"], 0)
        self.assertEqual(result["excess_pp"]["p975"], 0)

    def test_inversion_rebuilds_exit_and_retains_open(self):
        rng = random.Random(42)
        bars = []
        price = 100
        for i in range(746):
            close = price+rng.uniform(-.6,.6)
            bars.append(dict(ts=START+i*STEP, open=price, high=max(price, close)+.05,
                             low=min(price, close)-.05, close=close, volume=100))
            price = close
        for i in range(746,844):
            bars.append(dict(ts=START+i*STEP, open=price, high=price*1.08,
                             low=price, close=price, volume=10))
        m = Timeline(bars)
        s = m.signal("ETHUSD", 745, iso(START+746*STEP+1))
        self.assertTrue(s["paper_eligible"])
        pair = paired_plan(m, 745, s)
        paths = pair["paths"]
        self.assertEqual(paths["LONG"]["entry"], paths["SHORT"]["entry"])
        self.assertEqual(paths["LONG"]["status"], "TP")
        self.assertEqual(paths["SHORT"]["status"], "SL")
        self.assertAlmostEqual(portfolio([pair], ["LONG"])["net_eur"], 2.05)
        self.assertLess(portfolio([pair], ["SHORT"])["net_eur"], 0)
        self.assertNotIn("notional_eur", paths["LONG"])
        self.assertEqual(DEFAULTS["initial_eur"], 1000)
