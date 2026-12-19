"""Simulated spot accounts. No exchange client, private calls, keys or messages."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
from math import isclose, isfinite
from statistics import fmean

from paper_trading import DAY, STEP, iso
from quant_lab.regimes.logic import ARMS, SCENARIOS, WEEK

STARTING = 1000.
MINIMUM = 5.


def rule_for(p, rules):
    rule = rules.get(p, {})
    places = min(8, int(rule.get("lot_decimals", 8)))
    return (10**places, float(rule.get("ordermin", 0)), max(MINIMUM, float(rule.get("costmin", 0))))


def quote(data, p, day):
    for age in range(8):
        row = data[p].get(day-age*DAY)
        if row:
            return row["close"], age
    return 0., 8


def amount_for(nav, weight, scale, price):
    # Quote NAV at micro-dollar resolution before conversion to coin lots.
    # Otherwise a different order of float additions can move one lot on tiny prices.
    capital = Decimal(str(nav)).quantize(Decimal("0.000001"))
    value = capital*Decimal(str(weight))*scale
    return int(value/Decimal(str(price)))


def plan(data, t, target, lots, nav, rules):
    # The order size is final before today's fills become visible.
    batch = []
    for p in sorted(set(lots) | set(target)):
        scale, minimum, costmin = rule_for(p, rules)
        known, age = quote(data, p, t-DAY)
        goal = target.get(p, 0)
        if not known and goal:
            raise ValueError("No reference for a target")
        change = (amount_for(nav, goal, scale, known) if goal else 0)-lots.get(p, 0)
        if not change:
            continue
        size = abs(change)/scale
        reason = ("NO_MARK" if not known else "MIN_VOLUME" if size < minimum
                  else "MIN_VALUE" if size*known < costmin else "READY")
        batch.append(dict(pair=p, day=iso(t), change=change, scale=scale, known=known,
                          age=age, min_size=minimum, min_value=costmin, status=reason))
    return batch


def execute(data, t, batch, lots, cash, fee):
    queue = []
    for row in batch:
        if row["status"] != "READY":
            continue
        p = row["pair"]
        fill = data[p].get(t, {}).get("fill")
        if not fill:
            row["status"] = "NO_FILL"
            continue
        when, px = fill
        if not (t+STEP <= when <= t+4*STEP and not when % STEP and isfinite(px) and px > 0):
            raise ValueError("Ineligible fill")
        row.update(at=iso(when), price=px)
        queue.append((when, row["change"] > 0, p, row))
    for _, buy, p, row in sorted(queue):
        n = row["change"]
        value = n/row["scale"]*row["price"]
        fees = abs(value)*fee
        if abs(value) < row["min_value"]:
            row["status"] = "MIN_AT_FILL"
            continue
        if lots.get(p, 0)+n < 0:
            raise ValueError("Negative inventory")
        if value+fees > cash:
            row["status"] = "NO_CASH"
            continue
        row.update(status="BUY" if buy else "SELL", value=value, fee=fees)
        lots[p] = lots.get(p, 0)+n
        if lots[p] == 0:
            del lots[p]
        cash -= value+fees
    return cash


def simulate(data, steps, start, end, arm, case, rules):
    if arm not in ARMS or end <= start or (end-start)%WEEK:
        raise ValueError("Invalid calendar")
    fee = SCENARIOS[case]
    limits = rules if case == "venue" else {}
    nav = cash = peak = STARTING
    lots = {}
    trades, daily, weekly = [], [], [nav]
    gaps = Counter()
    residuals = {}
    for d in range(start, end+DAY, DAY):
        if (d-start)%WEEK == 0:
            weights = {} if d == end else steps[d]["weights"][arm]
            batch = plan(data, d, weights, lots, nav, limits)
            cash = execute(data, d, batch, lots, cash, fee)
            trades.extend(batch)
        holding = 0.
        for p, n in lots.items():
            px, age = quote(data, p, d-DAY if d == end else d)
            if age:
                gaps["carried" if age <= 7 else "zero_mark"] += 1
            value = n/rule_for(p, limits)[0]*px
            holding += value
            if d == end:
                residuals[p] = {"value": value, "lots": n, "age": age}
        nav = cash+holding
        if not isfinite(nav) or nav <= 0 or cash < 0:
            raise ValueError("Invalid balance")
        peak = max(peak, nav)
        daily.append(dict(date=iso(d)[:10], nav=nav, cash=cash, exposure=100*holding/nav,
                          drawdown=100*(1-nav/peak)))
        if (d-start+DAY)%WEEK == 0:
            weekly.append(nav)
    weekly[-1] = nav
    returns = [b/a-1 for a, b in zip(weekly, weekly[1:])]
    fees = sum(tr.get("fee", 0) for tr in trades)
    values = [tr["value"] for tr in trades if "value" in tr]
    if not isclose(cash, STARTING-sum(values)-fees, abs_tol=1e-8):
        raise ValueError("Ledger mismatch")
    stats = dict(final=nav, cash=cash, residual_usd=nav-cash, residuals=residuals,
                 net_pct=100*(nav/STARTING-1), cash_pct=100*(cash/STARTING-1),
                 max_drawdown_pct=max(r["drawdown"] for r in daily),
                 mean_exposure_pct=fmean(r["exposure"] for r in daily[:-1]),
                 peak_exposure_pct=max(r["exposure"] for r in daily),
                 fees=fees, traded=sum(map(abs, values)), fills=len(values),
                 smallest_fill=min(map(abs, values), default=None), gaps=dict(gaps),
                 status=dict(Counter(r["status"] for r in trades)),
                 no_rule=sorted({r["pair"] for r in trades if r["pair"] not in rules}))
    return {"stats": stats, "trades": trades, "daily": daily, "weekly": returns}
