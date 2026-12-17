import json
import unittest

from paper.account import PaperAccount, strength
from paper.report import build_report, summary


def trade(i, side, score, outcome, partition="oos", regime="RANGE"):
    sign = 1 if side == "LONG" else -1
    tp, sl = 100 + 5 * sign, 100 - sign
    return dict(candle_index=i, timestamp=f"2026-01-01T{i:02d}:00:00+00:00",
                entry=100, direction=side, take_profit=tp, stop_loss=sl,
                exit=tp if outcome == "TP" else sl, outcome=outcome, bars=1,
                score=score, timeframe="1h", allocation_pct=5,
                regime=regime, partition=partition)


def replay(*rows):
    hourly = {"records": list(rows), "signals": len(rows)}
    for name in ("train", "validation", "oos"):
        hourly[name] = {"closed": sum(r["outcome"] != "OPEN" and r["partition"] == name for r in rows)}
    return {"generated_at": "2026-01-02T00:00:00+00:00", "symbol": "BTCUSDT",
            "allocation_pct": 5, "timeframes": {"1h": hourly}}


class AccountTests(unittest.TestCase):
    def test_symmetric_scores(self):
        self.assertEqual(strength(85, "LONG"), strength(15, "SHORT"))
        for value in (float("nan"), -1, 101, True):
            with self.assertRaises(ValueError):
                strength(value, "LONG")

    def test_no_same_bar_fill_no_overlap_and_stop_first(self):
        account = PaperAccount()
        account.enter(8, "LONG", 100, 99, 105)
        with self.assertRaises(ValueError):
            account.on_closed_candle(8, 110, 90, 101)
        with self.assertRaises(ValueError):
            account.enter(9, "LONG", 100, 99, 105)
        self.assertIsNone(account.on_closed_candle(9, 104, 100, 103))
        fill = account.on_closed_candle(10, 106, 98, 102)
        self.assertEqual(fill["outcome"], "SL")
        self.assertAlmostEqual(account.balance, 10_000 - 500 * 0.0126)
        with self.assertRaises(ValueError):
            account.enter(10, "LONG", 100, 99, 105)

    def test_short_fees_once_and_compounding(self):
        account = PaperAccount()
        account.enter(2, "SHORT", 100, 101, 95)
        fill = account.on_closed_candle(3, 100, 95, 96)
        self.assertAlmostEqual(fill["net_pct"], 4.74)
        self.assertAlmostEqual(account.balance, 10023.70)
        account.enter(4, "LONG", 100, 99, 105)
        self.assertAlmostEqual(account.position.notional, 10023.70 * 0.05)

    def test_invalid_fills_preserve_position(self):
        a = PaperAccount()
        a.enter(1, "LONG", 100, 99, 105)
        with self.assertRaises(ValueError):
            a.settle(2, "TP", 101)
        with self.assertRaises(ValueError):
            a.on_closed_candle(3, 110, 90, 99)
        self.assertEqual((a.balance, a.last_index, a.ledger), (10_000, 1, []))

    def test_risk_limits(self):
        for config in ({"allocation_pct": 6}, {"initial": 0}, {"initial": float("inf")}):
            with self.assertRaises(ValueError):
                PaperAccount(**config)
        with self.assertRaises(ValueError):
            PaperAccount().enter(1, "SHORT", 100, 99, 105)


class ReportTests(unittest.TestCase):
    def test_score_confounded_by_direction(self):
        report = build_report(replay(trade(1, "LONG", 75, "SL"),
                                     trade(3, "LONG", 80, "SL"),
                                     trade(5, "SHORT", 25, "TP"),
                                     trade(7, "SHORT", 20, "TP")))
        self.assertEqual(report["legacy_raw_oos_lift_pp"], -100)
        for side in report["partitions"]["oos"]["sides"].values():
            self.assertEqual(side["tp_lift_pp"], 0)
            self.assertEqual(side["by_regime"]["RANGE"]["closed"], 2)

    def test_open_never_books_a_profit(self):
        report = build_report(replay(trade(1, "LONG", 80, "OPEN")))
        oos = report["partitions"]["oos"]
        self.assertEqual(oos["base_ledger"], [])
        self.assertEqual(oos["scenarios"]["base"]["balance"], 10_000)
        self.assertIsNotNone(oos["scenarios"]["base"]["open_position"])
        self.assertIsNone(oos["sides"]["LONG"]["tp_lift_pp"])
        self.assertEqual(report["oos_checks"]["base"]["status"], "INSUFFICIENT_SAMPLE")
        self.assertIn("n/a", summary(report))
        json.dumps(report, allow_nan=False)

    def test_oos_capital_independent_of_train_and_cost_order(self):
        train = trade(1, "LONG", 71, "TP", "train")
        test = trade(3, "SHORT", 9, "SL", regime="TREND_DOWN")
        report = build_report(replay(train, test))
        result = report["partitions"]["oos"]
        self.assertEqual(result["base_ledger"][0]["notional"], 500)
        self.assertEqual(set(result["sides"]["SHORT"]["by_regime"]), {"TREND_DOWN"})
        for scenario, loss in (("gross", 5), ("base", 6.30), ("stress", 7)):
            self.assertAlmostEqual(result["scenarios"][scenario]["balance"], 10_000 - loss)

    def test_reject_duplicate_invalid_or_missing_data(self):
        row = trade(1, "SHORT", 5, "SL")
        for data in (replay(), replay(row, row), replay(dict(row, timeframe="15m")),
                     replay(dict(row, score=92)), replay(dict(row, bars=0)),
                     replay(row, trade(3, "LONG", 74, "SL", "train"))):
            with self.assertRaises(ValueError):
                build_report(data)
