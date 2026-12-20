"""Small synthetic histories. No public prices or live trading required."""
from copy import deepcopy
from unittest import TestCase

from paper_trading import DAY, STEP
from quant_lab.rebalance.audit import position_risk, verify
from quant_lab.rebalance.replay import account
from quant_lab.rebalance.rules import targets
from quant_lab.rebalance.study import compare, criteria
from quant_lab.regimes.logic import BTC, WEEK, midnight

T = midnight("2026-03-02")


def fixtures():
    markets = {p:{d:dict(close=100.,fill=[d+STEP,100.]) for d in range(T-70*DAY,T+2*WEEK+1,DAY)}
               for p in (BTC,"ETHUSD")}
    def row(w):
        return dict(weights={"v34":w,"equal":w})
    step = dict(budget=.04,choices=[row({BTC:.004,"ETHUSD":.004}),row({BTC:.008})])
    return markets,{T:step,T+WEEK:deepcopy(step)}


def play(data,steps,policy):
    return account(data,None,{},steps,{},T,T+2*WEEK,1000,"standard",policy)


class OrderPolicies(TestCase):
    def test_switches_are_independent(self):
        data,steps = fixtures()
        for p,k,flag in [("wait",2,True),("full",2,False),("trim",1,True),("trim_only",1,False)]:
            weights, guard = targets(data,T,1000,{},steps[T],p)
            self.assertEqual((len(weights),guard),(k,flag))

    def test_no_accumulation(self):
        data,steps = fixtures()
        self.assertEqual(play(data,steps,"wait")["stats"]["fills"],0)
        self.assertEqual(play(data,steps,"trim")["stats"]["fills"],2)
        steps[T+WEEK]["choices"][0]["weights"]["v34"][BTC] = .006
        fresh = play(data,steps,"wait")
        orders = fresh["actions"][1]["orders"]
        self.assertAlmostEqual(sum(o.get("value",0) for o in orders),6.)
        self.assertEqual(fresh["stats"]["fills"],2)

    def test_forward_price_does_not_change_quantities(self):
        data,steps = fixtures()
        old = play(data,steps,"trim")["actions"][0]
        data[BTC][T]["fill"][1] = 50.
        current = play(data,steps,"trim")["actions"][0]
        self.assertEqual(old["orders"][0]["change"],current["orders"][0]["change"])
        self.assertEqual(current["orders"][0]["status"],"MIN_AT_FILL")

    def test_missing_quote_is_not_zero_risk(self):
        data,steps = fixtures()
        for d in range(T-9*DAY,T,DAY):
            del data[BTC][d]
        self.assertIsNone(position_risk(data,T,{BTC:0.},{"series":{}}))
        self.assertEqual(position_risk(data,T,{},{"series":{}}),0.)

    def test_tampering(self):
        data,steps = fixtures()
        r = play(data,steps,"wait")
        def audit():
            cache = {t:{"series":{}} for t in (T,T+WEEK,T+2*WEEK)}
            verify(data,None,{},steps,T,T+2*WEEK,1000,"standard","wait",r["actions"],r["stats"],[],cache)
        audit()
        r["actions"][0]["orders"][0]["status"] = "BUY"
        with self.assertRaises(ValueError):
            audit()

    def test_zero_risk_is_not_evidence(self):
        data,steps = fixtures()
        results = {p:play(data,steps,p) for p in ("wait","trim","full","trim_only")}
        summary = compare(steps,results)
        self.assertEqual(summary["both"],0)
        stats = {"standard":{p:r["stats"] for p,r in results.items()}}
        flags = criteria(stats,{"standard":summary},{"interval95_bp_per_week":[0.,0.]})
        self.assertFalse(flags["both_active"])
        self.assertFalse(flags["wait"]["interval"])
        self.assertFalse(flags["trim"]["interval"])
