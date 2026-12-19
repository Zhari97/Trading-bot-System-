"""Small deterministic tests without prices from the evaluation periods."""
from copy import deepcopy
from math import exp
from unittest import TestCase

from paper_trading import DAY, STEP
from quant_lab.regimes.logic import BTC, WEEK, classify, decide, midnight, panel, revert
from quant_lab.regimes.sim import execute, plan, simulate, amount_for

T = midnight("2025-01-06")


def series(slope=1, usd=2.e6):
    return {T-i*DAY: {"close": 100*exp(-i*slope*.001+.001*(i%2)), "usd": usd}
            for i in range(1, 367)}


def day(px=100, fill=100):
    return {"close": px, "usd": 2.e6, "fill": [T+STEP, fill]}


class Selection(TestCase):
    def test_past_only(self):
        data = {BTC: series(), "ETHUSD": series(-1)}
        expected = decide(data, T)
        data[BTC][T] = day(90000.)
        data[BTC][T+DAY] = day(0.)
        data["AAAUSD"] = {T: day(1234.)}
        self.assertEqual(decide(data, T), expected)

    def test_rank_limits_and_history(self):
        data = {f"C{i:02}USD": series(1, 2.e6+i) for i in range(12)}
        data.update(USDTUSD=series(1, 1.e9), EURUSD=series(1, 1.e9),
                    NILUSD=series(1, 9.99e5), TINYUSD=series(1, 1.e9), FLATUSD=series(1, 1.e9))
        del data["TINYUSD"][T-100*DAY]
        for v in data["FLATUSD"].values():
            v["close"] = 100
        self.assertEqual(panel(data, T), [f"C{i:02}USD" for i in range(11, 1, -1)])

    def test_market_states(self):
        for sign, state in [(1, "up"), (-1, "down")]:
            data = {BTC: series(sign), "ETHUSD": series(sign)}
            d = decide(data, T)
            self.assertEqual(d["state"], state)
            self.assertEqual(bool(sum(d["weights"]["adaptive"].values())), sign == 1)
        data[BTC][T-DAY]["close"] *= .8
        self.assertEqual(decide(data, T)["state"], "stress")
        del data[BTC][T-100*DAY]
        self.assertEqual(decide(data, T)["state"], "missing")

    def test_vol_stress_without_weekly_loss(self):
        data = {BTC: series()}
        for i in range(2, 20, 2):
            data[BTC][T-i*DAY]["close"] *= .90
        state, info = classify(data, T, [BTC])
        self.assertGreater(info["btc_week"], 0)
        self.assertGreater(info["btc_vol"], 1.)
        self.assertEqual(state, "stress")

    def test_tilt_preserves_exposure(self):
        d = decide({BTC: series(), "ETHUSD": series(-1)}, T)
        self.assertEqual(d["state"], "mixed")
        w = d["weights"]
        self.assertAlmostEqual(sum(w["adaptive"].values()), sum(w["regime"].values()))
        self.assertGreater(w["adaptive"]["ETHUSD"], w["regime"]["ETHUSD"])
        self.assertLess(w["adaptive"][BTC], w["regime"][BTC])
        for p, q in w["adaptive"].items():
            self.assertLessEqual(q, .75*w["full"][p]+1e-12)
            self.assertGreaterEqual(q, .25*w["full"][p]-1e-12)
        self.assertEqual(revert([4]*21), 0)

    def test_no_momentum_data(self):
        self.assertEqual(decide({}, T)["weights"]["adaptive"], {})
        with self.assertRaises(ValueError):
            decide({}, T+STEP)


class Fills(TestCase):
    def setUp(self):
        self.data = {BTC: {T-DAY: day(), T: day()}}
        self.rules = {BTC: dict(ordermin=".075", lot_decimals=2, costmin="1")}

    def batch(self, weight, limits=None):
        return plan(self.data, T, {BTC: weight}, {}, 1000, limits or {})

    def test_rounding_stable_for_low_price_assets(self):
        for price in [1.0905e-05, 0.00000001, 64000.]:
            first = amount_for(1082.6316466898722, .0315333333, 10**8, price)
            second = amount_for(1082.6316466898724, .0315333333, 10**8, price)
            self.assertEqual(first, second)

    def test_precision_and_both_minima(self):
        self.assertEqual(self.batch(.004)[0]["status"], "MIN_VALUE")
        self.assertEqual(self.batch(.005)[0]["status"], "READY")
        self.assertEqual(self.batch(.007, self.rules)[0]["status"], "MIN_VOLUME")
        row = self.batch(.0089, self.rules)[0]
        self.assertEqual((row["scale"], row["change"]), (100, 8))
        self.rules[BTC]["costmin"] = "10"
        self.assertEqual(self.batch(.0089, self.rules)[0]["status"], "MIN_VALUE")

    def test_at_fill_and_no_lookahead(self):
        b = self.batch(.005)
        self.data[BTC][T]["fill"][1] = 90
        self.assertEqual(b, self.batch(.005))
        lots = {}
        self.assertEqual(execute(self.data, T, b, lots, 1000, .0045), 1000)
        self.assertEqual(b[0]["status"], "MIN_AT_FILL")
        self.assertFalse(lots)

    def test_dust_is_not_cash(self):
        data = {BTC: {T+i*DAY: day(70) for i in range(-1, 8)}}
        data[BTC][T-DAY] = day()
        data[BTC][T+WEEK]["fill"] = [T+WEEK+STEP, 70]
        steps = {T: {"weights": {"adaptive": {BTC: .006}}}}
        r = simulate(data, steps, T, T+WEEK, "adaptive", "standard", {})["stats"]
        self.assertAlmostEqual(r["residual_usd"], 4.2)
        self.assertAlmostEqual(r["cash"], 1000-6-6*.0045)
        self.assertEqual(r["status"], {"BUY": 1, "MIN_VALUE": 1})

    def test_incomplete_execution(self):
        b, lots = self.batch(.02), {}
        self.data[BTC][T]["fill"] = [T, 120]
        with self.assertRaises(ValueError):
            execute(self.data, T, deepcopy(b), lots, 1000, .0045)
        self.data[BTC][T]["fill"] = None
        self.assertEqual(execute(self.data, T, b, lots, 1000, .0045), 1000)
        self.assertEqual(b[0]["status"], "NO_FILL")
        self.assertFalse(lots)

    def test_cash_and_exit(self):
        b, lots = self.batch(.02), {}
        self.assertEqual(execute(self.data, T, b, lots, 1, .0045), 1)
        self.assertEqual(b[0]["status"], "NO_CASH")
        b = self.batch(.02)
        cash = execute(self.data, T, b, lots, 1000, .0045)
        sell = plan(self.data, T, {}, lots, cash, {})
        cash = execute(self.data, T, sell, lots, cash, .0045)
        self.assertAlmostEqual(cash, 999.82)
        self.assertFalse(lots)
