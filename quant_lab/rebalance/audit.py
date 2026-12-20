"""Reconstruct the books from their saved trades, independent lots and cash."""
from __future__ import annotations

import csv
import json
from collections import Counter
from math import prod
from statistics import fmean

from paper_trading import DAY, STEP, iso
from quant_lab.evaluate import dump
from quant_lab.rebalance.rules import POLICIES
from quant_lab.rebalance.study import arguments
from quant_lab.regimes.audit import near
from quant_lab.regimes.logic import SCENARIOS, WEEK, midnight
from quant_lab.selection.logic import PERIODS
from quant_lab.selection.study import sources
from quant_lab.sizing.audit import constraint, convert, goals, price, require, risk_of
from quant_lab.sizing.logic import CAPITALS, decision


def position_risk(data,t,weights,cache):
    # A position is still held even after the price carry convention marks it at zero.
    if any(t-DAY not in data[p] for p in weights):
        return None
    return risk_of(data,t,weights,cache)


def verify(data, opens, limits, steps, start, end, capital, case, policy, tape, stats, weekly, caches):
    require(len(tape)==len(steps)+1,"incomplete tape")
    book, counts = Counter(), Counter()
    cash = peak = nav = last = float(capital)
    dd = fees = traded = 0.
    residues, errors, invested, risks = [], [], [], []
    missing = flat = active = 0
    for i,(t,row) in enumerate(zip(range(start,end+1,WEEK),tape,strict=True)):
        stop = t==end
        require(row["day"]==iso(t),"timestamp")
        near(row["nav_before"],nav)
        mode = "v34" if policy in ("trim","trim_only") else "raw_vol"
        weights = {} if stop else goals(data,t,steps[t],nav,limits,mode)
        require(row["target"]==weights,"basket")
        orders = {o["pair"]:o for o in row["orders"]}
        require(len(orders)==len(row["orders"]),"duplicated market")
        queue = []
        for p in set(weights)|set(book)|set(orders):
            px = price(data,p,t-DAY)
            scale,low,cost = constraint(limits,p)
            n = convert(nav,weights.get(p,0.),scale,px)-book[p]
            o = orders.get(p)
            require((n==0)==(o is None),"missing order")
            if not o:
                continue
            require(o["day"]==row["day"] and o["change"]==n and o["scale"]==scale,"quantity")
            near(o["known"],px)
            counts[o["status"]] += 1
            q = abs(n)/scale
            bar = data[p].get(t,{}).get("fill") if opens is None else opens.get(p,{}).get(t)
            skip = ("NO_MARK" if not px else "MIN_VOLUME" if q<low else "MIN_VALUE" if q*px<cost
                    else "NO_FILL" if not bar else None)
            if skip:
                require(o["status"]==skip and "value" not in o,"minimum or missing")
                continue
            clock,fill = bar
            require((t+STEP<=clock<=t+4*STEP if opens is None else clock==t+14400),"late execution")
            queue.append((clock,n>0,p,n,fill,n/scale*fill,cost,o))
        def fractions(lots):
            return {p:n/constraint(limits,p)[0]*price(data,p,t-DAY)/nav for p,n in lots.items() if n}
        for clock,buy,p,n,fill,value,cost,o in sorted(queue):
            skip = None
            if buy and policy in ("trim","wait"):
                proposed = fractions({**book,p:book[p]+n})
                risk = position_risk(data,t,proposed,caches[t])
                if risk is None:
                    skip = "UNKNOWN_RISK"
                elif risk>steps[t]["budget"]+1.e-10 or sum(proposed.values())>.25+1.e-10 or max(proposed.values())>.05+1.e-10:
                    skip = "RISK_CAP"
            fee = abs(value)*SCENARIOS[case]
            skip = skip or ("MIN_AT_FILL" if abs(value)<cost else "NO_CASH" if value+fee>cash else None)
            if skip:
                require(o["status"]==skip and "value" not in o,"risk or cash")
                continue
            require(o["status"]==("BUY" if buy else "SELL") and o["at"]==iso(clock),"trade")
            near(fill,o["price"])
            near(fee,o["fee"])
            near(value,o["value"])
            fees += fee
            traded += abs(value)
            cash -= value+fee
            book[p] += n
            require(cash>=0 and book[p]>=0,"unfunded position")
            if not book[p]:
                del book[p]
        near(cash,row["cash"])
        require(row["lots"]==dict(book),"inventory")
        w = fractions(book)
        risk = position_risk(data,t,w,caches[t])
        if risk is None:
            require(row["risk"] is None and row["gross"] is None,"missing risk")
        else:
            near(row["risk"],risk)
            near(row["gross"],sum(w.values()))
        if not stop:
            risks.append(risk)
            if steps[t]["budget"]:
                active += 1
                flat += int(not book)
                if risk is None:
                    missing += 1
                else:
                    errors.append(100*abs(risk-steps[t]["budget"]))
            if not weights and risk is not None and book:
                residues.append((sum(w.values())*nav,t,len(book)))
        for d in ([t-DAY] if stop else range(t,t+WEEK,DAY)):
            nav = cash+sum(n/constraint(limits,p)[0]*price(data,p,d) for p,n in book.items())
            if not stop:
                invested.append(100*(1-cash/nav))
            peak = max(peak,nav)
            dd = max(dd,100*(1-nav/peak))
        near(nav,row["nav_close"])
        if weekly and (stop or t<end-WEEK):
            near(weekly[i-1 if stop else i][policy],nav/last-1)
            last = nav
    if weekly:
        near(nav,capital*prod(1+float(w[policy]) for w in weekly))
    max_dust = max(residues,default=(0.,None,0))
    for k,v in dict(net_pct=100*(nav/capital-1),final=nav,cash=cash,residual=nav-cash,
                    fees=fees,fills=counts["BUY"]+counts["SELL"],traded=traded,max_drawdown_pct=dd,
                    active=active,flat=flat,unknown=missing,mean_exposure_pct=fmean(invested),
                    cash_goal_residual_weeks=len(residues),max_cash_goal_residual=max_dust[0]).items():
        near(stats[k],v)
    if errors:
        near(stats["mean_budget_error_pp"],fmean(errors))
    return counts,risks,max_dust


def audit(source,aux,fresh,out):
    inputs,meta = sources(source,aux,fresh)
    summary = json.loads((out/"summary.json").read_text())
    require(meta==summary["sources"] and summary["research_only"],"sources")
    with (out/"accounts.csv").open() as f:
        accounts = {(v["window"],v["capital"],v["scenario"],v["policy"]):v for v in csv.DictReader(f)}
    require(len(accounts)==288,"accounts")
    counts, peaks, gaps = Counter(), {}, {}
    for key,(data,opens,rules) in inputs.items():
        ccy,a,b = PERIODS[key]
        start,end = midnight(a),midnight(b)
        steps = {t:decision(data,t,ccy) for t in range(start,end,WEEK)}
        cache = {t:{"series":{}} for t in range(start,end+1,WEEK)}
        with (out/key/"weekly.csv").open() as f:
            weeks = list(csv.DictReader(f))
        for cap in map(str,CAPITALS):
            weekly = [r for r in weeks if r["capital"]==cap]
            for case in SCENARIOS:
                risks = {}
                for arm in POLICIES:
                    rows = list(map(json.loads,(out/key/f"{cap}_{case}_{arm}.jsonl").read_text().splitlines()))
                    stats = accounts[key,cap,case,arm]
                    totals,risk,dust = verify(data,opens,rules if case=="venue" else {},steps,start,end,int(cap),
                                              case,arm,rows,stats,weekly if case=="standard" else [],cache)
                    counts.update(totals)
                    risks[arm] = risk
                    unavailable = [r["day"] for r in rows if r["risk"] is None]
                    if unavailable:
                        gaps["/".join([key,cap,case,arm])] = unavailable
                    if dust[1] and arm in ("wait","trim"):
                        peaks["/".join([key,cap,case,arm])] = {"date":iso(dust[1])[:10],
                                                               "value":dust[0],"assets":dust[2]}
                pairs = [(x,y) for s,x,y in zip(steps.values(),risks["wait"],risks["trim"],strict=True)
                         if s["budget"] and x is not None and y is not None]
                metrics = summary["results"][key][cap]["scenarios"][case]
                require(sum(x>0 and y>0 for x,y in pairs)==metrics["both"],"active pair count")
                if pairs:
                    near(100*fmean(abs(x-y) for x,y in pairs),metrics["gap_pp"])
        print(key,"36 accounts verified",flush=True)
    stats = dict(accounts=len(accounts),references=len(accounts)//2,proposals=sum(counts.values()),
                 fills=counts["BUY"]+counts["SELL"],statuses=dict(counts))
    print("Audit",stats,flush=True)
    dump(out/"audit.json",dict(stats=stats,peak_residuals=peaks,unavailable_risk=gaps))


if __name__=="__main__":
    audit(**arguments())
