"""Chronological spot ledgers. Re-use the exact V3.1 fee and order semantics."""
from __future__ import annotations

from collections import Counter
from math import isclose, isfinite
from statistics import fmean

from paper_trading import DAY, iso
from quant_lab.brake.replay import fill_extension
from quant_lab.regimes.logic import SCENARIOS, WEEK
from quant_lab.regimes.sim import execute, plan, quote, rule_for
from quant_lab.sizing.logic import ARMS, MANAGED, choose, estimate, guard


def match(data, opens, d, batch, lots, cash, fee, nav, limits, cache, budget, managed):
    queue = []
    for row in batch:
        if row["status"] != "READY":
            continue
        p = row["pair"]
        bar = data[p].get(d,{}).get("fill") if opens is None else opens.get(p,{}).get(d)
        if not bar:
            row["status"] = "NO_FILL"
        else:
            queue.append((bar[0], row["change"]>0, p, row))
    # No credit for a pending or failed sale. Sizing stays frozen even after a gap.
    for _,buy,_,row in sorted(queue):
        if managed and buy:
            reason = guard(data,d,lots,nav,limits,cache,budget,row)
            if reason:
                row["status"] = reason
                continue
        if opens is None:
            cash = execute(data,d,[row],lots,cash,fee)
        else:
            cash = fill_extension(opens,d,[row],lots,cash,fee)
    return cash


def replay(data, opens, rules, steps, caches, start, end, capital, case, arm, liquidate=True):
    if (arm not in ARMS or not (capital>0) or (end-start)%WEEK or end<start
            or (liquidate and end == start)):
        raise ValueError("Invalid account or calendar")
    limits = rules if case=="venue" else {}
    cash = peak = nav = float(capital)
    lots, marks = {}, Counter()
    trades, days, actions, values = [], [], [], [nav]
    for d in range(start,end+DAY,DAY):
        if (d-start)%WEEK == 0:
            stop = liquidate and d == end
            step = None if stop else steps[d]
            budget = 0. if stop else step["budget"]
            targets = {} if stop else choose(data,d,nav,limits,step,arm)
            cache = caches.setdefault(d,{})
            batch = plan(data,d,targets,lots,nav,limits)
            cash = match(data,opens,d,batch,lots,cash,SCENARIOS[case],nav,limits,cache,budget,arm in MANAGED)
            trades.extend(batch)
            risk,gross,largest = estimate(data,d,lots,nav,limits,cache)
            actions.append(dict(day=iso(d),before=nav,target=targets,positions=lots.copy(),risk=risk,
                                gross=gross,largest=largest,cash=cash,stop=stop))
        holding = 0.
        for p,n in lots.items():
            px,age = quote(data,p,d-DAY if d == end else d)
            if age:
                marks["carried" if age <= 7 else "zero_mark"] += 1
            holding += n/rule_for(p,limits)[0]*px
        nav = cash+holding
        if cash < 0 or nav <= 0 or not isfinite(nav):
            raise ValueError("Unfunded account")
        peak = max(peak,nav)
        days.append([nav,cash,100*holding/nav,100*(1-nav/peak)])
        if (d-start+DAY)%WEEK == 0:
            values.append(nav)
    if liquidate:
        values[-1] = nav
    returns = [b/a-1 for a,b in zip(values,values[1:])]
    fees = sum(r.get("fee",0.) for r in trades)
    amounts = [r["value"] for r in trades if "value" in r]
    if not isclose(cash,capital-sum(amounts)-fees,abs_tol=1.e-7):
        raise ValueError("Cash reconciliation")
    active = [r for t,r in zip(steps,actions) if steps[t]["budget"]>0]
    counts = Counter(r["status"] for r in trades)
    stats = dict(final=nav,cash=cash,residual=nav-cash,net_pct=100*(nav/capital-1),
                 max_drawdown_pct=max(r[3] for r in days),fees=fees,traded=sum(map(abs,amounts)),
                 mean_exposure_pct=fmean(r[2] for r in days[:-1]) if len(days)>1 else None,
                 fills=len(amounts),status=dict(counts),marks=dict(marks),active=len(active),
                 flat=sum(not r["positions"] for r in active),
                 no_basket=sum(not any(r["target"].values()) for r in active),
                 blocked_buy_weeks=len({r["day"] for r in trades if r["change"]>0 and r["status"]!="BUY"}),
                 unknown=sum(r["risk"] is None for r in active),
                 above_budget=sum(r["risk"] is not None and r["risk"]>steps[t]["budget"]+1.e-10
                                  for t,r in zip(steps,actions)),
                 completed=len(returns),closed_week_value=values[-1])
    return dict(stats=stats,actions=actions,days=days,trades=trades,returns=returns)
