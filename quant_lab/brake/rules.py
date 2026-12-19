"""Frozen decisions. Neither the alert nor the order filter receives forward prices."""
from __future__ import annotations

from statistics import fmean

from paper_trading import DAY
from quant_lab.regimes.logic import BTC, WEEK, WINDOWS, decide
from quant_lab.regimes.sim import plan

EXTRA = "extension"
DATES = {**WINDOWS, EXTRA: ("2026-09-28", "2026-12-14")}
VARIANTS = {"v31": (False, False), "warning": (True, False),
            "minimum": (False, True), "v32": (True, True)}
LOOKBACK = 20
BREADTH = .30
BUY_MIN = .01


def warning(data, day, basket):
    """Test a closed daily snapshot without changing the last weekly universe."""
    levels = {}
    if not basket:
        return None
    for p in sorted(set(basket) | {BTC}):
        rows = [data.get(p, {}).get(day-i*DAY) for i in range(1, LOOKBACK+1)]
        if not all(rows):
            return None
        levels[p] = rows[0]["close"]/fmean(r["close"] for r in rows)-1
    breadth = sum(levels[p] > 0 for p in basket)/len(basket)
    return dict(flag=levels[BTC] < 0 and breadth <= BREADTH,
                btc_vs_mean=levels[BTC], breadth=breadth)


def calendar(data, start, end):
    steps, signals = {}, {}
    for t in range(start, end, WEEK):
        decision = steps[t] = decide(data, t)
        if not any(decision["weights"]["adaptive"].values()):
            continue
        for d in range(t, t+WEEK, DAY):
            row = warning(data, d, decision["universe"])
            signals[d] = dict(state=decision["state"], data=row)
            if row and row["flag"]:
                break
    return steps, signals


def trim(data, d, positions, nav, rules):
    """A single attempt to sell floor(lots/2). No purchases between Mondays."""
    inventory = {p: n//2 for p, n in positions.items() if n >= 2}
    return plan(data, d, {}, inventory, nav, rules)


def prepare(data, d, targets, cut, filter_buys, positions, nav, rules):
    if targets is None:
        orders = trim(data, d, positions, nav, rules) if cut else []
    else:
        goals = {p: w*.5 for p, w in targets.items()} if cut else targets
        orders = plan(data, d, goals, positions, nav, rules)
    for row in orders:
        if (filter_buys and row["status"] == "READY" and row["change"] > 0
                and row["known"]*row["change"]/row["scale"] < BUY_MIN*nav):
            row["status"] = "BUY_BUFFER"
    return orders
