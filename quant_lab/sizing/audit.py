"""Reconstruct every cash flow from the saved decisions and independent quotes."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal
from math import sqrt
from statistics import covariance, fmean

from paper_trading import DAY, STEP, epoch, iso
from quant_lab.evaluate import dump
from quant_lab.regimes.audit import near
from quant_lab.regimes.logic import SCENARIOS, WEEK, midnight
from quant_lab.selection.logic import PERIODS
from quant_lab.selection.study import sources
from quant_lab.sizing.logic import ARMS, CAPITALS, MANAGED
from quant_lab.sizing.study import arguments


def require(ok, label):
    if not ok:
        raise ValueError("V3.4 audit: "+label)


def price(data,p,t):
    return next((data[p][d]["close"] for d in range(t,t-8*DAY,-DAY) if d in data[p]),0.)


def constraint(limits,p):
    r = limits.get(p,{})
    return 10**min(8,int(r.get("lot_decimals",8))),float(r.get("ordermin",0)),max(5.,float(r.get("costmin",0)))


def convert(nav,weight,scale,px):
    return int(Decimal(f"{nav:.6f}")*Decimal(str(weight))*scale/Decimal(str(px))) if weight else 0


def risk_of(data,t,weights,cache):
    for p,n in weights.items():
        if not n or p in cache["series"]:
            continue
        if not all(d in data[p] for d in range(t-61*DAY,t,DAY)):
            return None
        cache["series"][p] = [data[p][d]["close"]/data[p][d-DAY]["close"]-1 for d in range(t-60*DAY,t,DAY)]
    total = 0.
    for p,n in weights.items():
        for q,m in weights.items():
            if n*m:
                if (p,q) not in cache:
                    cache[p,q] = max(0.,365*covariance(cache["series"][p],cache["series"][q]))
                total += n*m*cache[p,q]
    return sqrt(total)


def check_options(data,t,step,cache):
    for i,choice in enumerate(step["choices"]):
        pairs = step["universe"][:len(step["universe"])-i]
        for arm,w in choice["weights"].items():
            require(list(w)==pairs and sum(w.values())<=.25000001 and max(w.values())<=.05000001,
                    "prefix or capacity")
            risk = risk_of(data,t,w,cache)
            near(risk,choice["target"])
            require(risk <= step["budget"]+1.e-9 and risk<=.08000001,"target risk")
            vals = [v*sqrt(cache[p,p]) if arm=="v34" else v for p,v in w.items()]
            near(max(vals),min(vals))


def goals(data,t,step,capital,limits,arm):
    if arm == "legacy":
        return step["legacy"]
    for c in step["choices"]:
        allowed = True
        if arm in MANAGED:
            for w in c["weights"].values():
                for p,weight in w.items():
                    scale,lo,cost = constraint(limits,p)
                    px = data[p][t-DAY]["close"]
                    qty = convert(capital,weight,scale,px)/scale
                    if qty<lo or qty*px<cost:
                        allowed = False
                        break
                if not allowed:
                    break
        if allowed:
            return c["weights"]["v34" if arm in ("v34","raw_vol") else "equal"]
    return {}


def verify(data, opens, limits, steps, start, end, capital, case, arm, r, caches, weekly=None, final=True):
    trades = defaultdict(dict)
    for row in r["trades"]:
        t,p = int(epoch(row["day"])),row["pair"]
        require(start<=t<=end and (t-start)%WEEK==0 and p not in trades[t],"calendar or duplicate order")
        trades[t][p] = row
    nav = cash = peak = last = float(capital)
    dd = fees = turnover = 0.
    filled = 0
    book = Counter()
    require(len(r["actions"])==1+(end-start)//WEEK and len(r["days"])==1+(end-start)//DAY,"length")
    def weights(lots):
        return {p:n/constraint(limits,p)[0]*price(data,p,d-DAY)/nav for p,n in lots.items() if n}
    for i,d in enumerate(range(start,end+DAY,DAY)):
        if i%7==0:
            action = r["actions"][i//7]
            stop = final and d==end
            goal = {} if stop else goals(data,d,steps[d],nav,limits,arm)
            require(action["day"]==iso(d) and goal==action["target"] and action["stop"]==stop,"decision")
            near(nav,action["before"])
            queue = []
            for p in set(goal)|set(book)|set(trades[d]):
                px = price(data,p,d-DAY)
                scale,minimum,cost = constraint(limits,p)
                n = convert(nav,goal.get(p,0.),scale,px)-book[p]
                order = trades[d].get(p)
                require((n==0)==(order is None),"missing or spurious trade")
                if not order:
                    continue
                require(n==order["change"] and scale==order["scale"],"lot size")
                near(px,order["known"])
                bar = data[p].get(d,{}).get("fill") if opens is None else opens.get(p,{}).get(d)
                qty = abs(n)/scale
                reason = ("NO_MARK" if not px else "MIN_VOLUME" if qty<minimum else "MIN_VALUE" if qty*px<cost
                          else "NO_FILL" if not bar else None)
                if reason:
                    require(order["status"]==reason and "value" not in order,"minimum or missing")
                else:
                    when,fill = bar
                    require((d+STEP<=when<=d+4*STEP if opens is None else when==d+14400),"time")
                    queue.append((when,n>0,p,n,fill,n/scale*fill,cost,order))
            for when,buy,p,n,fill,value,cost,order in sorted(queue):
                reason = None
                if buy and arm in MANAGED:
                    trial = weights({**book,p:book[p]+n})
                    sigma = risk_of(data,d,trial,caches[d])
                    if sigma is None:
                        reason = "UNKNOWN_RISK"
                    elif (sigma>steps[d]["budget"]+1.e-10 or sum(trial.values())>.25+1.e-10
                          or max(trial.values())>.05+1.e-10):
                        reason = "RISK_CAP"
                fee = abs(value)*SCENARIOS[case]
                reason = reason or ("MIN_AT_FILL" if abs(value)<cost else "NO_CASH" if value+fee>cash else None)
                if reason:
                    require(order["status"]==reason and "value" not in order,"block reason")
                    continue
                require(order["at"]==iso(when) and order["status"]==("BUY" if buy else "SELL"),"fill")
                near(fill,order["price"])
                near(value,order["value"])
                near(fee,order["fee"])
                cash -= value+fee
                book[p] += n
                fees += fee
                turnover += abs(value)
                filled += 1
                require(book[p]>=0 and cash>=0,"short or leverage")
                if not book[p]:
                    del book[p]
            require(dict(book)==action["positions"],"inventory")
            near(cash,action["cash"])
            sigma = risk_of(data,d,weights(book),caches[d])
            if sigma is not None:
                near(sigma,action["risk"])
            else:
                require(action["risk"] is None,"unavailable risk")
        at = d-DAY if d==end else d
        nav = cash+sum(n/constraint(limits,p)[0]*price(data,p,at) for p,n in book.items())
        peak = max(peak,nav)
        dd = max(dd,100*(1-nav/peak))
        for x,y in zip(r["days"][i],[nav,cash,100*(1-cash/nav),100*(1-nav/peak)],strict=True):
            near(x,y)
        if ((i+1)%7==0 and (d!=end-DAY or not final)) or (d==end and final):
            j = (i-1)//7 if d==end else i//7
            near(r["returns"][j],nav/last-1)
            if weekly is not None:
                near(weekly[j][arm],nav/last-1)
            last = nav
    for k,v in dict(final=nav,fees=fees,traded=turnover,fills=filled,net_pct=100*(nav/capital-1),
                    max_drawdown_pct=dd,cash=cash,residual=nav-cash,closed_week_value=last).items():
        near(r["stats"][k],v)
    require(Counter(o["status"] for o in r["trades"])==r["stats"]["status"],"order statuses")
    return len(r["trades"]),filled


def audit(source,aux,fresh,out):
    inputs, meta = sources(source,aux,fresh)
    summary = json.loads((out/"summary.json").read_text())
    require(meta==summary["sources"] and summary["research_only"],"data provenance")
    details = {}
    for key,(data,opens,rules) in inputs.items():
        folder = out/key
        _,a,b = PERIODS[key]
        start,end = midnight(a),midnight(b)
        steps = {int(epoch(row["at"])):row for row in map(json.loads,(folder/"decisions.jsonl").read_text().splitlines())}
        require(list(steps)==list(range(start,end,WEEK)),"calendar")
        caches = {d:{"series":{}} for d in range(start,end+1,WEEK)}
        for t,step in steps.items():
            check_options(data,t,step,caches[t])
        with (folder/"weekly.csv").open() as f:
            weeks = list(csv.DictReader(f))
        counts = Counter()
        for capital in CAPITALS:
            weekly = [r for r in weeks if int(r["capital"])==capital]
            require(len(weekly)==len(steps),"CSV row count")
            info = summary["intervals"][key]["accounts"][str(capital)]
            for case in SCENARIOS:
                portfolios = {}
                for arm in ARMS:
                    r = json.loads((folder/f"{capital}_{case}_{arm}.json").read_text())
                    require(r["stats"]==info["cases"][case][arm],"summary mismatch")
                    portfolios[arm] = r["actions"]
                    orders,done = verify(data,opens,rules if case=="venue" else {},steps,start,end,capital,case,arm,
                                         r,caches,weekly if case=="standard" else None)
                    counts["accounts"] += 1
                    counts["orders"] += orders
                    counts["fills"] += done
                gaps = [100*abs(x["risk"]-y["risk"]) for s,x,y in zip(steps.values(),portfolios["v34"],portfolios["equal"])
                        if s["budget"] and x["risk"] is not None and y["risk"] is not None]
                if gaps:
                    near(fmean(gaps),info["risks"][case]["managed"]["mean_pp"])
        details[key] = dict(counts)
        print(key,details[key],flush=True)
    totals = {k:sum(r[k] for r in details.values()) for k in ("accounts","orders","fills")}
    dump(out/"audit.json",dict(intervals=details,totals=totals))
    print("Total",totals,flush=True)


if __name__ == "__main__":
    audit(**arguments())
