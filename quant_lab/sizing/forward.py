"""Fixed EUR evaluation. Public OHLC only. A tick cannot include future prices."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from paper_trading import DAY, epoch, iso
from quant_lab.brake.capture import H4
from quant_lab.evaluate import dump
from quant_lab.regimes.logic import WEEK, midnight
from quant_lab.sizing.audit import require, verify
from quant_lab.sizing.engine import replay
from quant_lab.sizing.logic import ARMS, CAPITALS, decision
from quant_lab.sizing.market import BASE, END, FIRST, PAIRS, SEED, START, WEEKS, collect, request

FIXED = "2f71a914a4273446546a41d052eaead3d036651e79278d15055047f89b9a3a04"
OUT = Path("sizing-forward")
TICK = Path(__file__).with_name("forward_date.txt")


def initial():
    raw = SEED.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==FIXED,"EUR seed")
    seed = json.loads(raw)
    require(set(seed)==set(PAIRS) and all(len(r)==(BASE-FIRST)//DAY for r in seed.values()),"coverage")
    data = {p:{FIRST+i*DAY:{"close":r[0],"usd":r[1]} for i,r in enumerate(seq) if r}
            for p,seq in seed.items()}
    snapshot = json.loads((SEED.parents[1]/"selection"/"locked.json").read_text())
    rules = {p:snapshot["rules"][p] for p in PAIRS}
    return data,rules


def validate_date(t, now):
    if t not in WEEKS or t+2*H4>now or now>=t+WEEK:
        raise ValueError("Only a completed 04:00 UTC bar in the specified week is eligible")


def unchanged(earlier, latest):
    require(set(earlier)==set(latest)==set(PAIRS),"EUR list")
    for p in PAIRS:
        for field in ("days","opens"):
            for key,price in earlier[p][field].items():
                require(latest[p][field].get(key)==price,"changed observations "+p)


def assess(t, bars, folder):
    data,rules = initial()
    require(t in WEEKS and set(bars)==set(data),"EUR inputs")
    final = t==END
    opens = {}
    for p,pack in bars.items():
        for key,(close,turnover) in pack["days"].items():
            d = int(key)
            require(BASE<=d<t and d%DAY==0 and close>0 and turnover>0,"invalid close")
            data[p][d] = dict(close=close,usd=turnover)
        opens[p] = {}
        for key,px in pack["opens"].items():
            d = int(key)
            require(d in WEEKS and d<=t and px>0,"invalid execution price")
            opens[p][d] = [d+H4,px]
    require(all(d in data["XBTEUR"] for d in range(FIRST,t,DAY)),"incomplete BTC reference")
    # Include today's rebalance unless this is the scheduled close.
    steps = {d:decision(data,d,"EUR") for d in range(START,t+(0 if final else WEEK),WEEK)}
    audits = {d:{"series":{}} for d in range(START,t+1,WEEK)}
    accounts, cache = {}, {}
    folder.mkdir(exist_ok=True,parents=True)
    dump(folder/"decisions.json",steps)
    dump(folder/"bars.json",bars)
    for capital in CAPITALS:
        accounts[str(capital)] = {}
        for arm in ARMS:
            r = replay(data,opens,rules,steps,cache,START,t,capital,"venue",arm,liquidate=final)
            verify(data,opens,rules,steps,START,t,capital,"venue",arm,r,audits,final=final)
            m = r["stats"]
            require(m["completed"]==(t-START)//WEEK,"forward clock")
            accounts[str(capital)][arm] = dict(
                closed_week_value=m["closed_week_value"],
                closed_net_pct=100*(m["closed_week_value"]/capital-1) if m["completed"] else None,
                fills_to_date=m["fills"],fees_to_date=m["fees"],open_positions=len(r["actions"][-1]["positions"]),
                residual_on_exit=m["residual"] if final else None)
            dump(folder/f"{capital}_{arm}.json",r)
    return dict(paper_only=True,currency="EUR",as_of=iso(t),completed=(t-START)//WEEK,final=final,accounts=accounts)


def run():
    t = midnight(TICK.read_text().strip())
    OUT.mkdir(exist_ok=True)
    if t==BASE:
        data,rules = initial()
        for p,bars in request(H4,BASE-DAY,BASE):
            require(bars[BASE-H4]["close"]==data[p][BASE-DAY]["close"],"cross-frequency price "+p)
        summary = dict(paper_only=True,preflight=True,pairs=len(rules),last_close_date=iso(BASE-DAY)[:10],
                       completed=0,first_monday=iso(START),last_monday=iso(END))
    else:
        validate_date(t,int(time.time()))
        bars = collect(t)
        prev = Path("previous/bars.json")
        if prev.exists():
            previous = json.loads(prev.read_text())
            unchanged(previous,bars)
            prev_summary = json.loads(prev.with_name("summary.json").read_text())
            old = int(epoch(prev_summary["as_of"]))
            require(START<=old<=t,"history order")
            for p in PAIRS:
                for field,cut in (("days",old-DAY),("opens",old)):
                    require({k:v for k,v in bars[p][field].items() if int(k)<=cut}==previous[p][field],
                            "retroactive data change")
        elif t>START:
            raise ValueError("Missing previous successful market snapshot")
        summary = assess(t,bars,OUT)
        summary["previous_observation"] = prev_summary["as_of"] if prev.exists() else None
    dump(OUT/"summary.json",summary)
    print("EUR paper verification",json.dumps(summary,sort_keys=True),flush=True)



if __name__ == "__main__":
    run()
