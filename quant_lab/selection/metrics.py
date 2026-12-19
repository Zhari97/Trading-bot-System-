"""Descriptive measurements on frozen weekly decisions and simulated orders."""
from __future__ import annotations

from collections import Counter, defaultdict
from statistics import fmean, median

from paper_trading import DAY, epoch, iso
from quant_lab.model import portfolio_risk
from quant_lab.regimes.logic import SCENARIOS, WEEK
from quant_lab.regimes.sim import STARTING, rule_for
from quant_lab.selection.logic import MATCHED, covariance_matrix


def measured(data, t, book, nav, limits):
    if not book:
        return 0.
    cov = covariance_matrix(data,t,book)
    if cov is None:
        return None
    w = {p:n/rule_for(p,limits)[0]*data[p][t-DAY]["close"]/nav for p,n in book.items()}
    return portfolio_risk(w,cov)


def realized_book(data, steps, result, limits):
    """Risk implied by filled lots, marked at ex ante prices on pre-order equity."""
    fills = defaultdict(list)
    for row in result["trades"]:
        if row["status"] in ("BUY","SELL"):
            fills[int(epoch(row["day"]))].append((row["pair"],row["change"]))
    book, risks = Counter(), []
    for i,t in enumerate(steps):
        for p,delta in fills[t]:
            book[p] += delta
            if book[p] < 0:
                raise ValueError("Negative balance")
            if not book[p]:
                del book[p]
        nav = result["daily"][i*7-1]["nav"] if i else STARTING
        risks.append(measured(data,t,book,nav,limits))
    return risks


def risk_gap(steps, risks):
    def group(active_only):
        gaps, missing = [], 0
        for i,step in enumerate(steps.values()):
            if active_only and not step["target"]:
                continue
            left,right = risks["v33"][i],risks["equal"][i]
            if left is None or right is None:
                missing += 1
            else:
                gaps.append(100*abs(left-right))
        return {"pairs":len(gaps),"missing":missing,"mean_abs_pp":fmean(gaps) if gaps else None,
                "median_abs_pp":median(gaps) if gaps else None,"max_abs_pp":max(gaps,default=None)}
    worst = max(max(s["risk"][a] for a in MATCHED)-min(s["risk"][a] for a in MATCHED)
                for s in steps.values())
    return dict(max_target_difference_pp=100*worst, all_weeks=group(False), active_weeks=group(True))


def entries(data, steps, opens):
    def opening(p, day):
        fill = data[p].get(day,{}).get("fill") if opens is None else opens[p].get(day)
        return fill[1] if fill else None
    previous = set()
    events, counts = [], Counter()
    fee = SCENARIOS["standard"]
    for t,step in steps.items():
        current = set(step["top"]) if step["target"] else set()
        added = sorted(current-previous)
        previous = current
        rest = sorted(set(step["universe"])-current)
        if not current:
            counts["cash"] += 1
        elif not rest:
            counts["no_comparator"] += 1
        elif not added:
            counts["no_entry"] += 1
        else:
            px = {p:(opening(p,t),opening(p,t+WEEK)) for p in step["universe"]}
            if not all(a and b for a,b in px.values()):
                counts["no_quotes"] += 1
                continue
            net = {p:b*(1-fee)/(a*(1+fee))-1 for p,(a,b) in px.items()}
            left, right = (fmean(net[p] for p in subset) for subset in (added,rest))
            events.append(dict(date=iso(t)[:10], additions=added, excluded=rest,
                               new_return=left, excluded_return=right, spread=left-right))
            counts["graded"] += 1
    stats = {k+"_pct":100*fmean(r[k] for r in events) if events else None
             for k in ("new_return","excluded_return","spread")}
    stats.update(weeks=len(events), wins=sum(v["spread"]>0 for v in events),counts=dict(counts))
    return stats, events


def timing(steps, returns):
    groups = {}
    for value, key in [(False,"cash"),(True,"invest")]:
        seq = [r for s,r in zip(steps.values(),returns,strict=True) if bool(s["target"]) == value]
        groups[key] = {"weeks":len(seq),"steady_net_bp":10000*fmean(seq) if seq else None}
    return groups
