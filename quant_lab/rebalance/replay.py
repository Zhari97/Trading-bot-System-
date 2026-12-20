"""Monday spot decisions, unfilled quantities expire, no live interfaces."""
from __future__ import annotations

from collections import Counter
from math import isclose, isfinite
from statistics import fmean

from paper_trading import DAY, iso
from quant_lab.rebalance.rules import targets
from quant_lab.regimes.logic import SCENARIOS, WEEK
from quant_lab.regimes.sim import plan, quote, rule_for
from quant_lab.sizing.engine import match
from quant_lab.sizing.logic import estimate


def account(data, opens, rules, steps, caches, start, end, capital, case, policy):
    if not capital>0 or start>=end or list(steps)!=list(range(start,end,WEEK)):
        raise ValueError("Invalid calendar or balance")
    limits = rules if case=="venue" else {}
    nav = cash = peak = float(capital)
    lots, reasons, actions = {}, Counter(), []
    weekly, exposure, deviation, dust = [nav], [], [], []
    fees = traded = dd = 0.
    blocked = flat = active = over = unknown = 0
    for t in range(start,end+1,WEEK):
        final = t==end
        step = steps.get(t)
        if final:
            weights, guard, budget = {}, False, 0.
        else:
            weights, guard = targets(data,t,nav,limits,step,policy)
            budget = step["budget"]
        # Recompute the delta from current inventory. A missed order never enters a queue.
        orders = plan(data,t,weights,lots,nav,limits)
        cache = caches.setdefault(t,{})
        cash = match(data,opens,t,orders,lots,cash,SCENARIOS[case],nav,limits,cache,budget,guard)
        for o in orders:
            reasons[o["status"]] += 1
            fees += o.get("fee",0.)
            traded += abs(o.get("value",0.))
        blocked += int(any(o["change"]>0 and o["status"]!="BUY" for o in orders))
        risk,gross,_ = estimate(data,t,lots,nav,limits,cache)
        if not final:
            if budget:
                active += 1
                flat += int(not lots)
                if risk is None:
                    unknown += 1
                else:
                    deviation.append(100*abs(budget-risk))
            if risk is not None and risk>budget+1.e-10:
                over += 1
            if not any(weights.values()) and gross:
                dust.append(gross*nav)
        record = dict(day=iso(t),nav_before=nav,target=weights,orders=orders,lots=lots.copy(),
                      cash=cash,risk=risk,gross=gross)
        for day in ([t-DAY] if final else range(t,t+WEEK,DAY)):
            holding = sum(n/rule_for(p,limits)[0]*quote(data,p,day)[0] for p,n in lots.items())
            nav = cash+holding
            if not isfinite(nav) or nav<=0 or cash<0:
                raise ValueError("Invalid equity")
            if not final:
                exposure.append(100*holding/nav)
            peak = max(peak,nav)
            dd = max(dd,100*(1-nav/peak))
        record["nav_close"] = nav
        actions.append(record)
        if final:
            weekly[-1] = nav
        else:
            weekly.append(nav)
    returns = [b/a-1 for a,b in zip(weekly,weekly[1:])]
    values = sum(o.get("value",0.) for a in actions for o in a["orders"])
    if not isclose(cash,capital-values-fees,abs_tol=1.e-7):
        raise ValueError("Unreconciled cash")
    stats = dict(net_pct=100*(nav/capital-1),max_drawdown_pct=dd,final=nav,cash=cash,residual=nav-cash,
                 fees=fees,fills=reasons["BUY"]+reasons["SELL"],traded=traded,active=active,flat=flat,
                 blocked_buy_weeks=blocked,unknown=unknown,above_budget=over,mean_exposure_pct=fmean(exposure),
                 cash_goal_residual_weeks=len(dust),max_cash_goal_residual=max(dust,default=0.),
                 mean_budget_error_pp=fmean(deviation) if deviation else None,
                 blocked_minimum=sum(reasons[s] for s in ("MIN_VALUE","MIN_VOLUME","MIN_AT_FILL")),
                 blocked_risk=reasons["RISK_CAP"]+reasons["UNKNOWN_RISK"])
    return dict(stats=stats,returns=returns,actions=actions)
