"""Small deterministic tests, no network and no historical archive required."""
import math
from copy import deepcopy
from unittest import TestCase

from paper_trading import DAY, STEP
from quant_lab.regimes.logic import BTC, WEEK, midnight
from quant_lab.selection.audit import check_step
from quant_lab.selection.diagnostic import counterfactual
from quant_lab.selection.logic import MATCHED, common
from quant_lab.selection.metrics import entries, measured, risk_gap

T = midnight("2026-03-02")


def series(drift=.002, jump=.009):
    d = {}
    for i in range(-14,367):
        t = T-i*DAY
        px = 100*math.exp(-i*drift+jump*(i%2))
        d[t] = {"close":px, "usd":4.e6, "fill":[t+STEP,px]}
    return d


def market():
    return {BTC:series(),"ETHUSD":series(.001,.012),"SOLUSD":series(.003),"ABCUSD":series(.0025)}


class Decisions(TestCase):
    def test_matched_and_capped(self):
        step = common(market(),T,"USD")
        self.assertGreater(step["target"],0)
        self.assertEqual(step["top"],["SOLUSD","ABCUSD"])
        for arm in MATCHED:
            self.assertAlmostEqual(step["risk"][arm],step["target"])
            self.assertLessEqual(max(step["weights"][arm].values()),.050000001)
            self.assertLessEqual(sum(step["weights"][arm].values()),.250000001)
        self.assertLess(step["target"],step["risk"]["legacy"])
        self.assertEqual(len(set(step["weights"]["equal"].values())),1)
        self.assertEqual(step["weights"]["v33"][BTC],0.)

    def test_new_month_excluded_from_rank(self):
        prices = market()
        prev = common(prices,T,"USD")
        prices[BTC][T-DAY]["close"] *= 1.15
        self.assertEqual(common(prices,T,"USD")["top"],prev["top"])
        prices[BTC][T-31*DAY]["close"] *= 4
        self.assertEqual(common(prices,T,"USD")["top"][0],BTC)

    def test_future_blind(self):
        data = market()
        expected = common(data,T,"USD")
        for r in data.values():
            r[T]["close"] = .01
            r[T]["fill"] = [T+STEP,1.e6]
            del r[T+WEEK]
        self.assertEqual(expected,common(data,T,"USD"))

    def test_euro_currency_separate(self):
        eur = {p[:-3]+"EUR":v for p,v in market().items()}
        result = common(eur,T,"EUR")
        self.assertTrue(all(x.endswith("EUR") for x in result["universe"]))
        self.assertAlmostEqual(result["target"],common(market(),T,"USD")["target"])
        with self.assertRaises(ValueError):
            common({**eur, BTC:series()},T,"EUR")

    def test_odd_ties_and_no_universe(self):
        data = {p:series() for p in (BTC,"XYZUSD","AAAUSD")}
        self.assertEqual(common(data,T,"USD")["top"],["AAAUSD",BTC])
        for ser in data.values():
            del ser[T-365*DAY]
        r = common(data,T,"USD")
        self.assertEqual(r["target"],0.)
        self.assertEqual(r["universe"],[])

    def test_cash_and_continuous_reference(self):
        data = {p:series(-.002) for p in market()}
        row = common(data,T,"USD")
        self.assertEqual(row["state"],"down")
        self.assertEqual(row["target"],0.)
        self.assertGreater(row["risk"]["steady"],0)
        self.assertLessEqual(row["risk"]["steady"],.0400001)

    def test_tampered_weights_and_rank(self):
        data = market()
        s = common(data,T,"USD")
        check_step(data,data,T,"USD",s)
        changed = deepcopy(s)
        changed["top"].reverse()
        with self.assertRaises(ValueError):
            check_step(data,data,T,"USD",changed)
        s["weights"]["v33"][BTC] = .01
        with self.assertRaises(ValueError):
            check_step(data,data,T,"USD",s)


class Measurement(TestCase):
    def test_no_mark_for_residual(self):
        data = market()
        self.assertGreater(measured(data,T,{BTC:10000000},1000.,{}),0)
        del data[BTC][T-2*DAY]
        self.assertIsNone(measured(data,T,{BTC:10000000},1000.,{}))
        self.assertEqual(measured(data,T,{},1000.,{}),0.)

    def test_missing_risk_not_zero(self):
        row = common(market(),T,"USD")
        result = risk_gap({T:row},{"v33":[None],"equal":[0.]})
        self.assertEqual(result["active_weeks"]["missing"],1)
        self.assertIsNone(result["active_weeks"]["mean_abs_pp"])

    def test_only_new_entries(self):
        data = market()
        row = common(data,T,"USD")
        score, events = entries(data,{T:row,T+WEEK:row},None)
        self.assertEqual(score["weeks"],1)
        self.assertEqual(score["counts"]["no_entry"],1)
        self.assertEqual(sorted(row["top"]),events[0]["additions"])
        self.assertTrue(events[0]["new_return"] > events[0]["excluded_return"])

    def test_require_complete_prices(self):
        data = market()
        row = common(data,T,"USD")
        del data[BTC][T+WEEK]["fill"]
        score, events = entries(data,{T:row},None)
        self.assertEqual(score["counts"],{"no_quotes":1})
        self.assertFalse(events)

    def test_only_minimum_removed(self):
        data = market()
        steps = {T:{"weights":{"v33":{BTC:.004}}}}
        retained = counterfactual(data,None,steps,T+WEEK,"v33",False)
        waived = counterfactual(data,None,steps,T+WEEK,"v33",True)
        self.assertEqual(retained["fills"],0)
        self.assertEqual(waived["fills"],2)
        self.assertGreater(waived["fees"],0.)
        self.assertEqual(waived["residual"],0.)
        del data[BTC][T]["fill"]
        self.assertEqual(counterfactual(data,None,steps,T+WEEK,"v33",True)["fills"],0)
