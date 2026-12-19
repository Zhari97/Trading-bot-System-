"""Diagnostics use future observations only after all decisions have been fixed."""
from __future__ import annotations

from collections import Counter, defaultdict
from math import prod
from statistics import fmean, stdev

from paper_trading import DAY, iso
from quant_lab.regimes.logic import BTC, WEEK


def equal_risk(a, b):
    if len(a) != len(b) or len(a) < 2:
        raise ValueError("Paired series required")
    x, y = stdev(a), stdev(b)
    if min(x, y) <= 1.e-12:
        return None
    scale_a, scale_b = min(x,y)/x, min(x,y)/y
    return dict(candidate_scale=scale_a, reference_scale=scale_b,
                difference_pp=100*(prod(1+v*scale_a for v in a)-prod(1+v*scale_b for v in b)))


def assess(series, day, end):
    if day+WEEK > end:
        return None
    prices = [series.get(day+i*DAY) for i in range(-1, 7)]
    if not all(prices):
        return None
    barrier = prices[0]["close"]*.95
    hits = [i for i in range(1, 8) if prices[i]["close"] <= barrier]
    return {"hit": bool(hits), "days": hits[0] if hits else None,
            "worst_pct": 100*(min(x["close"] for x in prices[1:])/prices[0]["close"]-1)}


def alarms(data, signals, start, end):
    controls = defaultdict(list)
    events = []
    missing = 0
    for d, info in sorted(signals.items()):
        if info["data"] is None:
            missing += 1
            continue
        result = assess(data[BTC], d, end)
        offset = (d-start)//DAY % 7
        key = info["state"], offset
        if info["data"]["flag"]:
            events.append(dict(date=iso(d)[:10], regime=key[0], weekday=offset,
                               feature=info["data"], outcome=result))
        elif result is not None:
            controls[key].append(result["hit"])
    for row in events:
        subset = controls[row["regime"], row["weekday"]]
        row.update(control_days=len(subset), control_hit_rate=fmean(subset) if subset else None)
    valid = [e for e in events if e["outcome"]]
    hits = [e for e in valid if e["outcome"]["hit"]]
    matched = [e for e in valid if e["control_days"]]
    stats = dict(alerts=len(events), valid=len(valid), hits=len(hits),
                 false_alerts=len(valid)-len(hits), unresolved=len(events)-len(valid),
                 no_control=len(valid)-len(matched), missing_input=missing,
                 mean_days_to_hit=fmean(e["outcome"]["days"] for e in hits) if hits else None,
                 by_weekday=dict(Counter(e["weekday"] for e in events)),
                 matched_hit_pct=100*fmean(e["outcome"]["hit"] for e in matched) if matched else None,
                 reference_hit_pct=100*fmean(e["control_hit_rate"] for e in matched) if matched else None)
    return stats, events
