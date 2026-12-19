"""Sizing, cash, timing and future-sample isolation tests."""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from paper_trading import DAY, STEP
from quant_lab.regimes.logic import BTC,WEEK
from quant_lab.regimes.sim import plan
from quant_lab.selection.test_selection import T, market
from quant_lab.sizing.audit import verify
from quant_lab.sizing.engine import match, replay
from quant_lab.sizing.forward import assess, initial, unchanged, validate_date
from quant_lab.sizing.logic import affordable, choose, decision, guard
from quant_lab.sizing.market import BASE, END, H4, PAIRS, START, checked


def candidate(weights):
    return {"weights":{"v34":weights,"equal":weights}}


class Sizing(TestCase):
    def test_inverse_volatility_and_equal(self):
        step = decision(market(),T,"USD")
        c = step["choices"][0]["weights"]
        self.assertGreater(c["v34"][BTC],c["v34"]["ETHUSD"])
        self.assertEqual(len(set(c["equal"].values())),1)
        self.assertEqual(len(step["choices"]),4)

    def test_no_prices_from_execution_day(self):
        data = market()
        prev = decision(data,T,"USD")
        data[BTC][T]["close"] *= 1.e4
        data[BTC][T]["fill"][1] = .01
        self.assertEqual(prev,decision(data,T,"USD"))

    def test_one_lot_below_threshold(self):
        data = market()
        data[BTC][T-DAY]["close"] = 100
        self.assertTrue(affordable(data,T,100,{},candidate({BTC:.05})))
        data[BTC][T-DAY]["close"] = 101
        self.assertFalse(affordable(data,T,100,{},candidate({BTC:.05})))

    def test_prefix_and_volume_constraint(self):
        data = market()
        step = {"choices":[candidate({BTC:.01,"ETHUSD":.01}),candidate({BTC:.04})]}
        self.assertEqual(choose(data,T,250,{},step,"v34"),{BTC:.04})
        self.assertEqual(choose(data,T,250,{},step,"raw_vol"),{BTC:.01,"ETHUSD":.01})
        self.assertEqual(choose(data,T,250,{BTC:{"ordermin":1}},step,"v34"),{})

    def test_guard_does_not_inhibit_sales(self):
        data = market()
        self.assertIsNone(guard(data,T,{BTC:100},1000,{}, {},0.,{"pair":BTC,"change":-100}))
        self.assertEqual(guard(data,T,{},1000,{}, {},0.,{"pair":BTC,"change":50000}),"RISK_CAP")

    def test_residual_with_incomplete_history(self):
        data = market()
        del data["ETHUSD"][T-2*DAY]
        self.assertEqual(guard(data,T,{"ETHUSD":1},1000,{}, {},.08,{"pair":BTC,"change":100}),"UNKNOWN_RISK")

    def test_sale_after_buy_cannot_free_up_risk(self):
        data = market()
        for p in data:
            data[p][T-DAY]["close"] = 100.
            data[p][T]["fill"] = [T+STEP,100.]
        data["ETHUSD"][T]["fill"][0] += STEP
        lots = {"ETHUSD":60000000}
        batch = plan(data,T,{BTC:.02},lots,1000,{})
        match(data,None,T,batch,lots,940,.0045,1000,{}, {},.08,True)
        self.assertEqual({r["pair"]:r["status"] for r in batch},{BTC:"RISK_CAP","ETHUSD":"SELL"})
        self.assertEqual(lots,{})

    def test_audit_rejects_modified_cash(self):
        data = market()
        steps = {t:decision(data,t,"USD") for t in (T,T+WEEK)}
        r = replay(data,None,{},steps,{},T,T+2*WEEK,1000,"standard","v34")
        def check():
            caches = {d:{"series":{}} for d in (T,T+WEEK,T+2*WEEK)}
            verify(data,None,{},steps,T,T+2*WEEK,1000,"standard","v34",r,caches)
        check()
        r["days"][1][1] -= .01
        with self.assertRaises(ValueError):
            check()


class Forward(TestCase):
    def test_date_gate(self):
        validate_date(START,START+2*H4)
        for t,now in [(START,START+H4),(START+DAY,START+2*DAY),(END+WEEK,END+WEEK+DAY),(START,START+WEEK)]:
            with self.assertRaises(ValueError):
                validate_date(t,now)

    def test_discard_forming_bar(self):
        bars = [[d,100,101,96,98,97,5,4] for d in (START,START+H4,START+2*H4)]
        bars[-1][1] = -1
        result = checked({"result":{"XBTEUR":bars,"last":1}},H4,START,START+2*H4,START+2*H4)
        self.assertEqual(list(result),[START,START+H4])

    def test_cannot_rewrite_observed_prices(self):
        prev = {p:{"days":{str(BASE):[100,1.e6]},"opens":{}} for p in PAIRS}
        latest = deepcopy(prev)
        latest["XBTEUR"]["days"][str(BASE)][0] = 110
        with self.assertRaises(ValueError):
            unchanged(prev,latest)

    def test_forward_first_week_intermediate_and_close(self):
        data,_ = initial()
        with TemporaryDirectory() as tmp:
            for t,expected in [(START,0),(START+WEEK,1),(END,13)]:
                prices = {}
                for p in PAIRS:
                    last = data[p][BASE-DAY]["close"]
                    prices[p] = {"days":{str(d):[last*(1.005**((d-BASE)//DAY)),3.e6] for d in range(BASE,t,DAY)},
                                 "opens":{str(d):last*(1.005**((d-BASE)//DAY)) for d in range(START,t+1,WEEK)}}
                result = assess(t,prices,Path(tmp))
                self.assertEqual(result["completed"],expected)
                self.assertEqual(result["final"],t==END)
                self.assertEqual(result["accounts"]["1000"]["v34"]["closed_net_pct"] is None,expected==0)
                self.assertEqual(len(json.loads((Path(tmp)/"1000_v34.json").read_text())["returns"]),expected)
