"""Chronological spot simulation with fixed order quantities and explicit fees."""
from __future__ import annotations

from collections import Counter
from math import isclose, isfinite
from statistics import fmean

from paper_trading import DAY, DEFAULTS, STEP, iso
from quant_lab.capture import START, END
from quant_lab.model import ARMS, allocate

SEED_CASH = 1000.
FEE = sum(DEFAULTS["costs"].get(k, 0) for k in
          ("entry_fee_pct", "exit_fee_pct", "slippage_pct", "spread_pct")) / 200
WEEK = 7*DAY


def schedule(data, start=START, end=END):
    if start >= end or (end-start) % WEEK:
        raise ValueError("Require whole weeks")
    return {t: allocate(data, t) for t in range(start, end, WEEK)}


def orders(data, day, targets, units, equity):
    """Submit quantities at yesterday's marks. Liquidations need no mark."""
    batch = {}
    for pair in sorted(set(units) | set(targets)):
        goal = targets.get(pair, 0.)
        qty = equity*goal/data[pair][day-DAY]["close"] if goal else 0.
        change = qty-units.get(pair, 0.)
        if change:
            batch[pair] = change
    return batch


def fill(data, day, batch, cash, units, fee, trades):
    quotes = []
    for p, change in batch.items():
        bar = data[p].get(day, {}).get("fill")
        if not bar:
            trades.append(dict(pair=p, day=iso(day), units=change, status="NO_FILL"))
            continue
        t, px = bar
        if not (day+STEP <= t <= day+4*STEP and not t % STEP and isfinite(px) and px > 0):
            raise ValueError("Bad execution bar")
        quotes.append((t, change > 0, p, px, change))
    for t, buy, p, px, qty in sorted(quotes):
        amount = qty*px
        cost = abs(amount)*fee
        if cash < amount+cost or units.get(p, 0.)+qty < 0:
            raise ValueError("Would require leverage or short selling")
        cash -= amount+cost
        units[p] = units.get(p, 0.)+qty
        if not units[p]:
            del units[p]
        trades.append(dict(day=iso(day), at=iso(t), pair=p, status="BUY" if buy else "SELL",
                           units=qty, price=px, value=amount, fee=cost))
    return cash


def replay(data, decisions, arm, fee=FEE, start=START, end=END):
    if arm not in ARMS or not (0 <= fee < 1):
        raise ValueError("Invalid scenario")
    cash = equity = peak = SEED_CASH
    units, marks, yearly, curve, trades = {}, {}, {}, [], []
    missing_marks = 0
    worst = 0
    for d in range(start, end+DAY, DAY):
        if (d-start) % WEEK == 0:
            target = decisions[d]["weights"][arm] if d < end else {}
            batch = orders(data, d, target, units, equity)
            cash = fill(data, d, batch, cash, units, fee, trades)
        if d == end and units:
            raise ValueError(f"Unliquidated positions {sorted(units)}")
        for p in units:
            if d in data[p]:
                marks[p] = data[p][d]["close"]
            else:
                missing_marks += 1
        holdings = sum(q*marks[p] for p, q in units.items())
        equity = cash+holdings
        if not isfinite(equity) or cash < 0 or equity <= 0:
            raise ValueError("Invalid NAV")
        peak = max(peak, equity)
        dd = 100*(1-equity/peak)
        worst = max(worst, dd)
        curve.append(dict(date=iso(d)[:10], equity=equity, exposure_pct=100*holdings/equity,
                          cash=cash, drawdown_pct=dd))
        yearly[iso(d)[:4]] = equity
    weekly = [SEED_CASH]+[r["equity"] for r in curve[6::7]]
    if len(weekly) != 1+(end-start)//WEEK:
        raise ValueError("Incomplete calendar")
    weekly[-1] = equity  # charge the final liquidation to the last week
    returns = [b/a-1 for a, b in zip(weekly, weekly[1:])]
    fees = sum(r.get("fee", 0) for r in trades)
    flows = sum(r.get("value", 0) for r in trades)
    if not isclose(SEED_CASH-flows-fees, equity, abs_tol=1e-8):
        raise ValueError("Cash flow mismatch")
    by_year = {}
    before = SEED_CASH
    for year, value in yearly.items():
        by_year[year] = 100*(value/before-1)
        before = value
    summary = dict(final=equity, net_pct=100*(equity/SEED_CASH-1), fees=fees, annual_pct=by_year,
                   max_drawdown_pct=worst, average_exposure_pct=fmean(r["exposure_pct"] for r in curve[:-1]),
                   peak_exposure_pct=max(r["exposure_pct"] for r in curve),
                   traded=sum(abs(r.get("value", 0)) for r in trades),
                   executions=dict(Counter(r["status"] for r in trades)), missing_marks=missing_marks)
    return dict(summary=summary, curve=curve, trades=trades, weekly=returns)
