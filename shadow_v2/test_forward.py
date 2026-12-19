"""Offline regression scenarios. Never contact an exchange."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from kraken_backtest import Timeline
from paper_trading import STEP, epoch, iso
from shadow_v2 import audit, collector, forward
from shadow_v2.engine import Unavailable, aggregate, decide

PAIR = "ETHUSD"
FIRST = int(epoch("2030-01-01T00:00:00Z"))


def bars(sign=1):
    values = []
    for i in range(720):
        start = 100+sign*i*.005
        close = start+sign*(.065 if i == 719 else .005)
        wick = .003 if i == 719 else .02
        values.append(dict(ts=FIRST+i*STEP, open=start, close=close, low=min(start, close)-wick,
                           high=max(start, close)+wick, volume=2000 if i == 719 else 1000))
    return values


def clock(t):
    return datetime.fromtimestamp(t, timezone.utc)


def book(px, now):
    return {"received": now-1, "bids": [[px*.9999, 100]], "asks": [[px*1.0001, 100]]}


class Engine(unittest.TestCase):
    def setUp(self):
        self.bars = bars()
        self.t = self.bars[-1]["ts"]
        self.now = self.t+STEP+100
        self.px = self.bars[-1]["close"]
        self.book = book(self.px, self.now)

    def evaluate(self):
        return decide(PAIR, self.bars, self.t, self.now, self.book)

    def test_long_and_short(self):
        for sign, side in [(1, "LONG"), (-1, "SHORT")]:
            self.bars = bars(sign)
            self.book = book(self.bars[-1]["close"], self.now)
            signal = self.evaluate()
            self.assertEqual(signal["reason"], "ACCEPTED")
            self.assertTrue(signal["paper_eligible"])
            self.assertEqual(signal["direction"], side)
            self.assertEqual(signal["trade_plan"]["direction"], side)

    def test_ignore_future_and_drop_partial_bars(self):
        expected = self.evaluate()
        self.bars.append({"ts": self.t+STEP, "close": -1})
        self.assertEqual(expected, self.evaluate())
        complete = aggregate(self.bars[1:-2], 16)
        self.assertEqual(complete[0]["ts"], FIRST+16*STEP)
        self.assertEqual(complete[-1]["ts"], FIRST+688*STEP)
        self.assertEqual(len(complete), 43)

    def test_candle_validation(self):
        self.bars[-1]["high"] = 0
        with self.assertRaisesRegex(Unavailable, "INVALID_BAR"):
            self.evaluate()
        self.bars = bars()
        self.bars.pop(-3)
        with self.assertRaisesRegex(Unavailable, "MISSING_BAR"):
            self.evaluate()
        self.bars = self.bars[-671:]
        with self.assertRaisesRegex(Unavailable, "SHORT_HISTORY"):
            self.evaluate()

    def test_strict_clock(self):
        for now in [self.t+STEP, self.t+2*STEP]:
            with self.assertRaisesRegex(Unavailable, "OUTSIDE_WINDOW"):
                decide(PAIR, self.bars, self.t, now, self.book)
        self.book["received"] = self.now-11
        with self.assertRaisesRegex(Unavailable, "STALE_BOOK"):
            self.evaluate()

    def test_volume_shock_range(self):
        self.bars[-1]["volume"] = 0
        self.assertEqual(self.evaluate()["reason"], "LOW_VOLUME")
        self.bars[-1]["high"] += 1
        self.assertEqual(self.evaluate()["reason"], "EXTREME")
        self.bars = bars(0)
        self.assertEqual(self.evaluate()["reason"], "RANGE")

    def test_order_book(self):
        self.book["asks"][0][1] = 1
        self.book["asks"].append([self.px*1.002, 1000])
        self.assertEqual(self.evaluate()["reason"], "SHALLOW_BOOK")
        self.book = book(self.px*1.01, self.now)
        self.assertEqual(self.evaluate()["reason"], "QUOTE_OUTSIDE_ZONE")
        self.book["bids"][0][0] = self.px
        self.assertEqual(self.evaluate()["reason"], "WIDE_SPREAD")
        self.book["asks"][0][0] = self.px
        with self.assertRaisesRegex(Unavailable, "CROSSED_BOOK"):
            self.evaluate()
        self.book = book(self.px, self.now)
        self.book["bids"].append([self.px, 1])
        with self.assertRaisesRegex(Unavailable, "UNORDERED_BOOK"):
            self.evaluate()


class Books(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        forward.initialize(self.root)
        self.bars = bars()
        self.t = self.bars[-1]["ts"]
        self.now = self.t+STEP+100
        self.px = self.bars[-1]["close"]
        self.row = Timeline(self.bars).signal(PAIR, 719, iso(self.now-50), lookback=720)
        self.row["closed_bar_count"] = 720
        self.snap = {PAIR: {"book": book(self.px, self.now), "now": self.now}}

    def first(self, run=1):
        return forward.update(self.root, run, "a"*40, "b"*40, [self.row], {PAIR: self.bars},
                              self.snap, clock(self.now))

    def test_same_candle_counted_once(self):
        state = self.first()
        self.assertEqual(state["matched"], 1)
        self.assertEqual(self.first(), state)
        self.assertEqual(self.first(2), state)
        self.assertIn("Piano ammesso", collector.display(state))
        self.assertEqual(state["accounts"]["v2"]["counts"], {"PENDING": 1})
        self.assertFalse(state["real_orders"])

    def test_changed_v1_decision_excludes_both(self):
        self.row["score"] += 1
        state = self.first()
        self.assertEqual(state["excluded"], {"V1_MISMATCH": 1})
        self.assertFalse(any(acc["plans"] for acc in state["accounts"].values()))

    def test_batch_ends_after_entry_deadline(self):
        state = forward.update(self.root, 1, "a"*40, "b"*40, [self.row], {PAIR: self.bars},
                               self.snap, clock(self.t+2*STEP))
        self.assertEqual(state["excluded"], {"OUTSIDE_WINDOW": 1})
        self.assertEqual(state["matched"], 0)

    def test_unavailable_book_excludes_both(self):
        self.snap = {PAIR: {"error": "BOOK_UNAVAILABLE"}}
        self.assertEqual(self.first()["excluded"], {"BOOK_UNAVAILABLE": 1})

    def test_ledger_corruption_is_detected(self):
        state = self.first()
        log = self.root/"scans"/(state["history"]["day"]+".jsonl")
        log.write_text(log.read_text().replace("ACCEPTED", "REJECTED"))
        with self.assertRaises(ValueError):
            forward.restore(self.root)

    def test_no_reset_no_unmarked_change(self):
        with self.assertRaises(ValueError):
            forward.initialize(self.root)
        with patch.object(forward, "rules", return_value={}):
            with self.assertRaises(ValueError):
                forward.restore(self.root)

    def later(self, offset):
        self.first()
        _, ledgers, directions = forward.restore(self.root)
        self.assertIn(PAIR, forward.required_markets(ledgers, directions))
        start = self.t+2*STEP
        px = self.px+offset
        rows = [dict(ts=start+i*STEP, open=px, low=px, high=px*1.06, close=px*1.01,
                     volume=1000) for i in range(16)]
        # A different pair is scanned now. ETH still needs an outcome.
        extra = dict(self.row, signal_candle_utc=iso(rows[-1]["ts"]), pair="XBTUSD")
        return forward.update(self.root, 2, "a"*40, "b"*40, [extra], {PAIR: rows},
                              {}, clock(start+16*STEP+2))

    def test_scan_time_must_follow_launch(self):
        journal = self.root/"example.jsonl"
        journal.write_text(json.dumps(self.row))
        self.assertTrue(audit.follows_launch(self.root, journal))
        journal.write_text(json.dumps(dict(self.row, timestamp_utc=iso(1))))
        self.assertFalse(audit.follows_launch(self.root, journal))

    def test_daily_link_and_totals(self):
        self.assertEqual(audit.verify_all(self.root), (0, 0))
        state = self.later(0)
        self.assertEqual(audit.verify_all(self.root), (2, 2))
        state["matched"] += 1
        forward.write(self.root/"summary.json", state)
        with self.assertRaisesRegex(ValueError, "matched observations"):
            audit.verify_all(self.root)

    def test_settlement_outside_universe(self):
        result = self.later(0)
        self.assertEqual(result["accounts"]["v2"]["balance_eur"], 1002.05)
        self.assertEqual(result["accounts"]["v2"]["costs_eur"], .45)
        self.assertEqual(result["accounts"]["v1"]["balance_eur"], 1000)
        self.assertEqual(result["four_hours"]["v2"]["counts"], {"HIT": 1})
        self.assertEqual(result["missed_intervals"], 16)
        _, ledgers, directions = forward.restore(self.root)
        self.assertEqual(forward.required_markets(ledgers, directions), set())

    def test_direction_includes_missed_entries(self):
        state = self.later(1)
        self.assertEqual(state["accounts"]["v2"]["counts"], {"NO_FILL": 1})
        self.assertEqual(state["four_hours"]["v2"]["accuracy_pct"], 100)
        self.assertEqual(state["accounts"]["v2"]["balance_eur"], 1000)
