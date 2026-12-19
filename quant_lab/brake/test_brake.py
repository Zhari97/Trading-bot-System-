"""Offline regression tests for early action and its counterfactuals."""
import math
from copy import deepcopy
from unittest import TestCase

from paper_trading import DAY, STEP
from quant_lab.brake.capture import FIRST, H4, series
from quant_lab.brake.metrics import alarms, assess, equal_risk
from quant_lab.brake.replay import fill_extension, replay
from quant_lab.brake.rules import calendar, prepare, warning
from quant_lab.regimes.logic import BTC, WEEK, midnight

T = midnight("2026-03-02")


def series_up():
    return {T-i*DAY: dict(close=100*math.exp(-i*.002+.0015*(i%2)), usd=3.e6,
                         fill=[T-i*DAY+STEP, 100.]) for i in range(-14, 367)}


class Decisions(TestCase):
    def test_breadth_boundary(self):
        coins = {p: series_up() for p in [BTC]+[str(i) for i in range(9)]}
        for p in [BTC]+[str(i) for i in range(6)]:
            coins[p][T-DAY]["close"] *= .9
        self.assertTrue(warning(coins, T, list(coins))["flag"])
        self.assertEqual(warning(coins, T, list(coins))["breadth"], .3)
        coins["0"] = series_up()
        self.assertFalse(warning(coins, T, list(coins))["flag"])
        coins[BTC][T-DAY]["close"] = 200
        self.assertFalse(warning(coins, T, list(coins))["flag"])

    def test_missing_and_future_bars(self):
        prices = {BTC: series_up()}
        expected = warning(prices, T, [BTC])
        prices[BTC][T]["close"] = .01
        self.assertEqual(warning(prices, T, [BTC]), expected)
        del prices[BTC][T-18*DAY]
        self.assertIsNone(warning(prices, T, [BTC]))

    def test_first_signal_only(self):
        prices = {BTC: series_up()}
        for i in range(7):
            prices[BTC][T+i*DAY]["close"] = 90-i
        steps, signals = calendar(prices, T, T+WEEK)
        self.assertEqual(steps[T]["state"], "up")
        self.assertEqual(list(signals), [T,T+DAY])
        self.assertTrue(signals[T+DAY]["data"]["flag"])
        r = replay(prices, steps, signals, T, T+WEEK, "warning", "standard", {})
        self.assertEqual(r["stats"]["interventions"], {"intraweek_sale": 1})
        self.assertEqual([x["status"] for x in r["trades"]], ["BUY","SELL","SELL"])
        self.assertEqual(r["trades"][1]["change"], -(r["trades"][0]["change"]//2))

    def test_daily_stress_does_not_add_risk(self):
        prices = {BTC: series_up()}
        lots = {BTC: 22000001}
        rows = prepare(prices, T+DAY, None, True, True, lots, 1000., {})
        self.assertEqual(rows[0]["change"], -11000000)
        self.assertEqual(lots, {BTC: 22000001})
        self.assertFalse(prepare(prices,T+DAY,None,False,True,lots,1000.,{}))

    def test_purchase_floor_only(self):
        prices = {BTC: series_up()}
        prices[BTC][T-DAY]["close"] = 100
        def status(goal, position=0, cut=False):
            return prepare(prices, T, {BTC:goal}, cut, True, {BTC:position}, 1000, {})[0]
        self.assertEqual(status(.007)["status"], "BUY_BUFFER")
        self.assertEqual(status(.01)["status"], "READY")
        self.assertEqual(status(.004)["status"], "MIN_VALUE")
        self.assertEqual(status(0.,7000000)["status"], "READY")
        self.assertEqual(status(.012,5000000)["status"], "BUY_BUFFER")
        self.assertEqual(status(.02,cut=True)["change"], 10000000)

    def test_missing_days_and_opening_price(self):
        bars = {FIRST+k*H4: {"volume":2., "open":100+k, "close":101+k} for k in range(6)}
        days, opens = series(bars)
        self.assertEqual(days[FIRST], [106, 1272.])
        self.assertEqual(opens[FIRST], 101)
        del bars[FIRST+4*H4]
        days, opens = series(bars)
        self.assertNotIn(FIRST, days)
        self.assertEqual(opens[FIRST], 101)

    def test_distinct_clocks_and_lots(self):
        px = {BTC:series_up()}
        rows = prepare(px,T,{BTC:.03},False,False,{},1000.,{})
        with self.assertRaises(ValueError):
            fill_extension({BTC:{T:[T+STEP, 100]}}, T, deepcopy(rows), {}, 1000., .0045)
        lots = {}
        cash = fill_extension({BTC:{T:[T+H4, 100]}}, T, rows, lots, 1000., .0045)
        self.assertAlmostEqual(cash, 1000.-lots[BTC]/1.e8*100*1.0045)
        sell = prepare(px,T,{},False,True,lots,cash,{})
        self.assertAlmostEqual(fill_extension({}, T, sell, lots, cash, .0045), cash)
        self.assertEqual(sell[0]["status"], "NO_FILL")
        self.assertTrue(lots)


class Evidence(TestCase):
    def test_only_future_losses(self):
        data = {T+i*DAY: {"close":100.} for i in range(-3, 8)}
        data[T-2*DAY]["close"] = 150.
        data[T+WEEK]["close"] = 50.
        self.assertFalse(assess(data,T,T+WEEK)["hit"])
        data[T+6*DAY]["close"] = 95.
        self.assertEqual(assess(data,T,T+WEEK)["days"], 7)
        self.assertIsNone(assess(data,T,T+6*DAY))
        del data[T+2*DAY]
        self.assertIsNone(assess(data,T,T+WEEK))

    def test_control_requires_same_regime_weekday(self):
        data = {BTC:series_up()}
        def point(state, hit):
            return dict(state=state, data={"flag":hit})
        signals = {T:point("mixed", True), T+DAY:point("up", True),
                   T+WEEK:point("mixed", False), T+WEEK+DAY:point("mixed", False)}
        stats, rows = alarms(data, signals, T, T+2*WEEK)
        self.assertEqual([r["control_days"] for r in rows], [1,0])
        self.assertEqual(stats["false_alerts"], 2)
        self.assertEqual(stats["no_control"], 1)

    def test_scale_down_without_leverage(self):
        data = [.04, -.03, .02]
        ans = equal_risk(data,[.5*x for x in data])
        self.assertAlmostEqual(ans["difference_pp"], 0.)
        self.assertEqual(ans["reference_scale"], 1.)
        self.assertEqual(ans["candidate_scale"], .5)
        self.assertIsNone(equal_risk(data, [0.]*3))


class Integrity(TestCase):
    def test_refuse_mutated_inputs(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from quant_lab.brake.restore import restore
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"intraday.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "intraday inputs"):
                restore(folder, folder)
            self.assertFalse((folder/"manifest.json").exists())

    def test_audit_detects_mutated_lot(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from quant_lab.brake.audit import reconcile
        from paper_trading import iso
        data = {BTC: series_up()}
        steps, signals = calendar(data, T, T+2*WEEK)
        result = replay(data, steps, signals, T, T+2*WEEK, "v31", "standard", {})
        days = [dict(date=r["date"], v31_nav=r["nav"], v31_cash=r["cash"], v31_exposure=r["exposure"])
                for r in result["daily"]]
        weeks = [{"v31": v} for v in result["returns"]]
        self.assertEqual(result["trades"][0]["day"], iso(T))
        with TemporaryDirectory() as tmp:
            def verify():
                p = Path(tmp)/"v31_standard.jsonl"
                p.write_text("".join(json.dumps(r)+"\n" for r in result["trades"]))
                reconcile(p.parent, data, None, {}, steps, {}, T, T+2*WEEK, "v31", "standard",
                          result["stats"], days, weeks)
            verify()
            result["trades"][0]["change"] -= 1
            with self.assertRaisesRegex(ValueError, "quantity"):
                verify()
