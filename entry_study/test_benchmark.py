"""Offline checks for the estimand and permutation logic. No data downloads."""
import json
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from entry_study.benchmark import (ARCHIVE, DESIGNS, PRICES, QUARTER, START, DAY, STEP,
                                   LOOKBACK, Timeline, assign, distribution, groups_for,
                                   load_prices, resolver, stratum, summarize)
from paper_trading import DEFAULTS, account, iso

T = START + 10 * DAY + 1


def synthetic(high=100.1, low=99.9, opening=100):
    bars = [dict(ts=T - 1 + (i - LOOKBACK)*STEP, open=100, high=100.1, low=99.9,
                 close=100, volume=10) for i in range(LOOKBACK+97)]
    bars[LOOKBACK].update(high=300, low=1)
    bars[LOOKBACK+1].update(open=opening, high=high, low=low)
    market = Timeline(bars)
    s = market.signal("XBTUSD", LOOKBACK-1, iso(T))
    return resolver({"XBTUSD": market}, {T: {"XBTUSD": (LOOKBACK-1, s)}})


class TestEntryStudy(unittest.TestCase):
    def test_strata_control_calendar_and_markets(self):
        day = "same_day_4h"
        clock = "same_month_clock"
        pairs = ["B", "A"]
        for d in DESIGNS:
            self.assertEqual(stratum(T, pairs, d), stratum(T, pairs[::-1], d))
            self.assertNotEqual(stratum(T, pairs, d), stratum(T, ["B"], d))
        self.assertEqual(stratum(T, pairs, day), stratum(T+15*STEP, pairs, day))
        self.assertNotEqual(stratum(T, pairs, day), stratum(T+16*STEP, pairs, day))
        self.assertNotEqual(stratum(T, pairs, day), stratum(T+DAY, pairs, day))
        self.assertEqual(stratum(T, pairs, clock), stratum(T+DAY, pairs, clock))
        self.assertNotEqual(stratum(T, pairs, clock), stratum(T+STEP, pairs, clock))
        self.assertNotEqual(stratum(T, pairs, clock), stratum(T+31*DAY, pairs, clock))

    def test_matches_ignore_outcomes_and_include_unoccupied_slots(self):
        slots = {T+i*STEP: {"A": "never read", "B": None} for i in range(5)}
        slots[T+5*STEP] = {"A": None}
        plans = {T: (("A", "SHORT"), ("B", "LONG")), T+STEP: (("A", "LONG"),)}
        blocks = groups_for(slots, plans, "same_day_4h")
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0][1], tuple(T+i*STEP for i in range(5)))
        seen = set()
        for seed in range(50):
            choices = list(assign(blocks, random.Random(seed)))
            self.assertEqual(choices, list(assign(blocks, random.Random(seed))))
            self.assertEqual(len(set(d for t, d in choices)), len(plans))
            moved = {d: plans[t] for t, d in choices}
            self.assertEqual(Counter(moved.values()), Counter(plans.values()))
            seen.add(choices[0][1])
        self.assertEqual(seen, set(blocks[0][1]))

    def test_reject_unmatched_source(self):
        with self.assertRaises(ValueError):
            groups_for({T: {"A": 1}}, {T+STEP: (("A", "LONG"),)}, "same_day_4h")

    def test_artificial_side_rebuild_and_next_full_open(self):
        resolve = synthetic(high=106)
        long = resolve(T, "XBTUSD", "LONG")
        short = resolve(T, "XBTUSD", "SHORT")
        self.assertEqual(long["entry_at"], iso(T-1+STEP))
        self.assertEqual((long["status"], short["status"]), ("TP", "SL"))
        self.assertEqual(long["trade_plan"]["entry"], 100)
        self.assertEqual(long["trade_plan"]["stop_loss"], 99.5)
        self.assertAlmostEqual(short["trade_plan"]["stop_loss"], 100.5)
        self.assertEqual(synthetic(high=102, opening=101)(T, "XBTUSD", "LONG")["status"], "NO_FILL")
        self.assertEqual(synthetic(high=106, low=98)(T, "XBTUSD", "LONG")["status"], "AMBIGUOUS")
        self.assertEqual(synthetic()(T, "XBTUSD", "LONG")["status"], "TIMEOUT")

    def test_future_changes_outcome_but_never_price_or_stop(self):
        up = synthetic(high=108)(T, "XBTUSD", "LONG")
        down = synthetic(low=95)(T, "XBTUSD", "LONG")
        self.assertEqual(up["trade_plan"], down["trade_plan"])
        self.assertNotEqual(up["status"], down["status"])
        result = account([up], DEFAULTS, iso(START))
        self.assertAlmostEqual(result["net_eur"], 2.05)
        self.assertAlmostEqual(result["costs_eur"], .45)
        self.assertNotIn("notional_eur", up)

    def test_ties_count_against_signal_and_monte_carlo_plus_one(self):
        def row(x):
            return {"net_eur": x, "return_pct": x / 10}
        s = summarize(row(-10), [row(x) for x in (-30, -20, -10, 5)])
        self.assertEqual(s["upper_tail_mc"], 3/5)
        self.assertEqual(s["positive_accounts"], 1)
        self.assertEqual(s["bot_minus_median_pp"], .5)
        self.assertEqual(summarize(row(10), [row(0)]*4999)["upper_tail_mc"], 1/5000)
        self.assertEqual(distribution([None, 42])["n"], 1)
        self.assertIsNone(distribution([None]))

    def test_modified_input_rejected_before_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manifest.json").write_text(json.dumps({
                "prices_sha256": PRICES, "archive_sha256": ARCHIVE, "quarter": QUARTER}))
            (root / "prices.json").write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "Source changed"):
                load_prices(root)
