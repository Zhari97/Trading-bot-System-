"""Chronological research replay. Only the extension uses a four-hour execution bar."""
from __future__ import annotations

from collections import Counter
from math import isclose, isfinite
from statistics import fmean, stdev

from paper_trading import DAY, iso
from quant_lab.brake.capture import H4
from quant_lab.brake.rules import VARIANTS, prepare
from quant_lab.regimes.logic import SCENARIOS, WEEK
from quant_lab.regimes.sim import STARTING, execute, quote, rule_for


def fill_extension(opens, d, batch, lots, cash, fee):
    for row in sorted(batch, key=lambda x: (x["change"]>0, x["pair"])):
        if row["status"] != "READY":
            continue
        p, change = row["pair"], row["change"]
        bar = opens.get(p, {}).get(d)
        if not bar:
            row["status"] = "NO_FILL"
            continue
        t, px = bar
        if t != d+H4 or not isfinite(px) or px <= 0:
            raise ValueError("Unexpected four-hour quote")
        row.update(at=iso(t), price=px)
        value = change/row["scale"]*px
        cost = abs(value)*fee
        if abs(value) < row["min_value"]:
            row["status"] = "MIN_AT_FILL"
        elif cash < value+cost:
            row["status"] = "NO_CASH"
        else:
            if lots.get(p, 0)+change < 0:
                raise ValueError("Short position")
            cash -= value+cost
            lots[p] = lots.get(p, 0)+change
            if not lots[p]:
                del lots[p]
            row.update(status="BUY" if change > 0 else "SELL", value=value, fee=cost)
    return cash


def replay(data, steps, signals, start, end, variant, case, rules, opens=None):
    if start >= end or (end-start)%WEEK:
        raise ValueError("Incomplete calendar")
    cut_enabled, floor_enabled = VARIANTS[variant]
    limits = rules if case == "venue" else {}
    fee = SCENARIOS[case]
    trades, days, lots = [], [], {}
    weekly = [STARTING]
    cash = peak = nav = STARTING
    notifications = Counter()
    marks = Counter()
    for d in range(start, end+DAY, DAY):
        alert = (signals.get(d, {}).get("data") or {}).get("flag", False)
        cut = cut_enabled and alert
        monday = (d-start)%WEEK == 0
        target = (steps[d]["weights"]["adaptive"] if d < end else {}) if monday else None
        batch = prepare(data, d, target, cut, floor_enabled, lots, nav, limits)
        if opens is None:
            cash = execute(data, d, batch, lots, cash, fee)
        else:
            cash = fill_extension(opens, d, batch, lots, cash, fee)
        if cut:
            if monday:
                notifications["half_weekly_target"] += 1
            elif any(r["status"] == "SELL" for r in batch):
                notifications["intraweek_sale"] += 1
            else:
                notifications["intraweek_no_sale"] += 1
        trades.extend(batch)
        holding = 0.
        for p, n in lots.items():
            px, age = quote(data, p, d-DAY if d == end else d)
            if age:
                marks["carried" if age <= 7 else "zero_mark"] += 1
            holding += n/rule_for(p, limits)[0]*px
        nav = cash+holding
        if not isfinite(nav) or nav <= 0 or cash < 0:
            raise ValueError("Non-positive NAV or leverage")
        peak = max(peak, nav)
        days.append(dict(date=iso(d)[:10], nav=nav, cash=cash, drawdown=100*(1-nav/peak),
                         exposure=100*holding/nav, alert=alert, cut=cut))
        if (d-start+DAY)%WEEK == 0:
            weekly.append(nav)
    weekly[-1] = nav
    returns = [b/a-1 for a, b in zip(weekly, weekly[1:])]
    fees = sum(r.get("fee", 0) for r in trades)
    values = [r["value"] for r in trades if "value" in r]
    if not isclose(cash, STARTING-sum(values)-fees, abs_tol=1.e-8):
        raise ValueError("Cash does not match orders")
    status = Counter(r["status"] for r in trades)
    stats = dict(final=nav, cash=cash, residual_usd=nav-cash, net_pct=100*(nav/STARTING-1),
                 max_drawdown_pct=max(r["drawdown"] for r in days),
                 mean_exposure_pct=fmean(r["exposure"] for r in days[:-1]),
                 annual_vol_pct=100*stdev(returns)*52**.5 if len(returns)>1 else None,
                 fees=fees, traded=sum(map(abs, values)), fills=len(values), status=dict(status),
                 interventions=dict(notifications), marks=dict(marks))
    return dict(stats=stats, trades=trades, daily=days, returns=returns)
