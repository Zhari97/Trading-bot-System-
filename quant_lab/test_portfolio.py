"""Small deterministic tests without external prices or credentials."""
import math
import unittest
from statistics import stdev

from paper_trading import DAY, STEP
from quant_lab.capture import START, WARM, daily
from quant_lab.evaluate import paired
from quant_lab.model import ARMS, GROSS, MAX_WEIGHT, TOTAL_RISK, allocate, stats
from quant_lab.replay import FEE, WEEK, fill, orders, replay


def sequence(direction=1, sigma=.01):
    return {START-(366-i)*DAY: {"close": 100*math.exp(direction*i*.001 + sigma*(i % 2)),
                                "usd": 2_000_000} for i in range(366)}


def point(day, px=100, fill_px=100):
    return {"close": px, "usd": 5e6, "fill": [day+STEP, fill_px]}


class Portfolio(unittest.TestCase):
    def test_isolation(self):
        coins = {"a": sequence(), "b": sequence(-1)}
        first = allocate(coins, START)
        for series in coins.values():
            series[START] = point(START, 1_000_000)
            series[START+DAY] = point(START+DAY, .00001)
        self.assertEqual(allocate(coins, START), first)
        self.assertGreater(first["weights"]["trend"]["a"], 0)
        self.assertEqual(first["weights"]["trend"]["b"], 0)
        self.assertGreater(first["weights"]["risk"]["b"], 0)
        self.assertGreater(first["weights"]["matched"]["b"], 0)

    def test_votes(self):
        seq = sequence()
        seq[START-366*DAY]["close"] *= 3
        f = stats(seq, START)[1]
        self.assertAlmostEqual(f["score"], 1/3)
        seq[START-91*DAY]["close"] *= 3
        self.assertEqual(stats(seq, START)[1]["score"], 0)

    def test_vol_sizing(self):
        seq = sequence(sigma=.06)
        prices = [v["close"] for v in seq.values()][-61:]
        ann = stdev([b/a-1 for a, b in zip(prices, prices[1:])])*math.sqrt(365)
        f = stats(seq, START)[1]
        self.assertAlmostEqual(f["vol"], ann)
        self.assertAlmostEqual(f["base"], .025/ann)
        self.assertEqual(stats(sequence(), START)[1]["base"], MAX_WEIGHT)

    def test_correlated_positions_and_caps(self):
        coins = {str(n): sequence(sigma=.052) for n in range(10)}
        outcome = allocate(coins, START)
        for arm in ("risk", "trend"):
            weights = outcome["weights"][arm]
            self.assertLessEqual(sum(weights.values()), GROSS+1e-10)
            self.assertLessEqual(max(weights.values()), MAX_WEIGHT)
            self.assertAlmostEqual(outcome["risk"][arm], TOTAL_RISK)
            self.assertAlmostEqual(sum(weights.values())*outcome["factors"]["0"]["vol"], TOTAL_RISK)
        small = allocate({str(n): sequence() for n in range(10)}, START)
        self.assertAlmostEqual(sum(small["weights"]["trend"].values()), GROSS)

    def test_matched_and_abstention(self):
        d = allocate({"a": sequence(), "b": sequence(-1), "c": sequence(sigma=.055)}, START)
        w = d["weights"]
        self.assertAlmostEqual(sum(w["trend"].values()), sum(w["matched"].values()))
        self.assertEqual(w["trend"]["b"], 0)
        self.assertGreater(w["matched"]["b"], 0)
        self.assertFalse(any(allocate({"b": sequence(-1)}, START)["weights"]["matched"].values()))

    def test_gaps_and_volume(self):
        coins = {k: sequence() for k in ("short", "illiquid", "flat")}
        del coins["short"][START-150*DAY]
        for row in coins["illiquid"].values():
            row["usd"] = 100
        for row in coins["flat"].values():
            row["close"] = 99
        d = allocate(coins, START)
        self.assertEqual(d["reasons"], dict(short="history", illiquid="liquidity", flat="flat"))
        for arm in ARMS:
            self.assertEqual(d["weights"][arm], {})

    def test_daily_has_first_eligible_execution(self):
        rows = [dict(ts=WARM+k*STEP, open=10+k, close=20+k, volume=int(k!=1))
                for k in (0, 1, 2, 4, 95)]
        r = daily(rows)[WARM]
        self.assertEqual(r["fill"], [WARM+2*STEP, 12])
        self.assertEqual(r["close"], 115)
        self.assertEqual(r["usd"], 20+22+24+115)
        self.assertIsNone(daily([rows[-1]])[WARM]["fill"])
        with self.assertRaises(ValueError):
            daily(rows+rows[:1])

    def test_amount_does_not_use_next_open(self):
        past = {START-DAY: point(START-DAY), START: point(START, fill_px=900)}
        batch = orders({"a": past}, START, {"a": .05}, {}, 1000)
        self.assertEqual(batch, {"a": .5})
        past[START]["fill"] = [START+STEP, .01]
        self.assertEqual(batch, orders({"a": past}, START, {"a": .05}, {}, 1000))

    def test_round_trip_marks_and_final_cost(self):
        data = {"a": {t: point(t) for t in range(START-DAY, START+WEEK+DAY, DAY)}}
        data["a"][START+2*DAY]["close"] = 80
        plan = {START: {"weights": {"trend": {"a": .05}}}}
        r = replay(data, plan, "trend", end=START+WEEK)
        self.assertAlmostEqual(FEE, .0045)
        self.assertAlmostEqual(r["summary"]["fees"], .45)
        self.assertAlmostEqual(r["summary"]["final"], 999.55)
        self.assertAlmostEqual(r["weekly"][0], -.00045)
        self.assertAlmostEqual(r["summary"]["max_drawdown_pct"], 1.0225)
        self.assertEqual(len(r["trades"]), 2)
        self.assertEqual(r["curve"][-1]["exposure_pct"], 0)
        data["a"][START+WEEK]["fill"] = None
        with self.assertRaisesRegex(ValueError, "Unliquidated"):
            replay(data, plan, "trend", end=START+WEEK)

    def test_fail_closed_and_partial_data(self):
        rows = {"a": {START: point(START)}}
        with self.assertRaises(ValueError):
            fill(rows, START, {"a": 11}, 1000, {}, FEE, [])
        with self.assertRaises(ValueError):
            fill(rows, START, {"a": -1}, 1000, {}, FEE, [])
        rows["a"][START]["fill"] = [START, 3]
        with self.assertRaises(ValueError):
            fill(rows, START, {"a": 1}, 1000, {}, FEE, [])
        rows["a"][START]["fill"] = None
        trades, units = [], {"a": 5}
        self.assertEqual(fill(rows, START, {"a": -5}, 1000, units, FEE, trades), 1000)
        self.assertEqual(units, {"a": 5})
        self.assertEqual(trades[0]["status"], "NO_FILL")

    def test_same_week_pairing(self):
        x = [.001, -.003, .005, .006, .01]
        self.assertEqual(paired(x, x)["interval95_bp_per_week"], [0., 0.])
        for val in paired([v+.001 for v in x], x)["interval95_bp_per_week"]:
            self.assertAlmostEqual(val, 10)
        with self.assertRaises(ValueError):
            paired(x, x[:-1])
