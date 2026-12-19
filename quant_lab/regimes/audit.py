"""Reconcile signal timing, position lots and every simulated NAV from the saved tapes."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from math import isclose, prod, sqrt
from statistics import median, stdev, covariance, fmean

from paper_trading import DAY, STEP, epoch, iso
from quant_lab.regimes.capture import SOURCE, load
from quant_lab.regimes.logic import ARMS, BTC, EXCLUDE, WINDOWS, SCENARIOS, WEEK, midnight
from quant_lab.regimes.study import OUT


def check(ok, label):
    if not ok:
        raise ValueError("V3.1 audit failed: "+label)


def near(a, b):
    check(isclose(float(a), float(b), abs_tol=1.e-7, rel_tol=1.e-10), f"{a} versus {b}")


def check_basket(data, row, t):
    volumes, changes = {}, {}
    for p, series in data.items():
        if p[:-3] in EXCLUDE or t-366*DAY not in series or t-DAY not in series:
            continue
        if not all(d in series for d in range(t-366*DAY, t, DAY)):
            continue
        volume = median(series[d]["usd"] for d in range(t-30*DAY, t, DAY))
        if volume < 1.e6:
            continue
        r = [series[d]["close"]/series[d-DAY]["close"]-1 for d in range(t-60*DAY, t, DAY)]
        if stdev(r)*sqrt(365) > 1.e-12:
            volumes[p], changes[p] = volume, r
    best = sorted(volumes, key=lambda p: (-volumes[p], p))[:10]
    check(row["universe"] == best, "weekly liquidity rank")
    w = row["weights"]
    near(sum(w["regime"].values()), sum(w["adaptive"].values()))
    if row["state"] != "mixed":
        check(w["regime"] == w["adaptive"], "unexpected tilt")
    if row["state"] in {"down", "missing", "stress"}:
        check(not any(w["adaptive"].values()), "cash target")
    if best and all(d in data[BTC] for d in range(t-200*DAY, t, DAY)):
        closes = [data[BTC][d]["close"] for d in range(t-200*DAY, t, DAY)]
        vol = stdev([closes[i]/closes[i-1]-1 for i in range(-20, 0)])*sqrt(365)
        def rising(p):
            return data[p][t-DAY]["close"] > fmean(data[p][d]["close"] for d in range(t-200*DAY, t, DAY))
        n = sum(rising(p) for p in best)
        expected = ("stress" if vol >= 1 or closes[-1]/closes[-8] <= .85 else
                    "up" if rising(BTC) and 5*n >= 3*len(best) else
                    "down" if closes[-1] < fmean(closes) and 5*n <= 2*len(best) else "mixed")
        check(row["state"] == expected, "regime")
    else:
        check(row["state"] == "missing", "missing inputs")
    cv = {(p, q): max(0, covariance(changes[p], changes[q])*365) for p in best for q in best}
    for arm in ARMS:
        b = w[arm]
        check(set(b) == set(best) and all(0 <= v <= .05000001 for v in b.values()), "weights")
        check(sum(b.values()) <= .25000001, "gross cap")
        risk = sqrt(sum(a*c*cv[p, q] for p, a in b.items() for q, c in b.items()))
        check(risk <= .08000001, "portfolio risk")


def reconcile(folder, data, rules, steps, start, end, arm, case, stats, days, weeks):
    grouped = defaultdict(dict)
    counts = Counter()
    for line in (folder/f"{arm}_{case}.jsonl").read_text().splitlines():
        row = json.loads(line)
        d, p = int(epoch(row["day"])), row["pair"]
        check(start <= d <= end and (d-start)%WEEK == 0 and p not in grouped[d], "order calendar")
        grouped[d][p] = row
        counts[row["status"]] += 1
    check(counts == stats["status"], "status count")
    book = Counter()
    cash = peak = nav = prev_week = 1000.
    fees = dd = traded = 0.
    marks, exposures, residuals = Counter(), [], []
    def constraints(p):
        r = rules.get(p, {}) if case == "venue" else {}
        return 10**min(8, int(r.get("lot_decimals", 8))), float(r.get("ordermin", 0)), max(5., float(r.get("costmin", 0)))
    for i, d in enumerate(range(start, end+DAY, DAY)):
        if (d-start)%WEEK == 0:
            targets = steps[d]["weights"][arm] if d < end else {}
            for p in sorted(set(book) | set(targets) | set(grouped[d])):
                scale, vol, least = constraints(p)
                px = next((data[p][d-k*DAY]["close"] for k in range(1, 9) if d-k*DAY in data[p]), 0.)
                w = targets.get(p, 0.)
                desired = int(Decimal(f"{nav:.6f}")*Decimal(str(w))*scale/Decimal(str(px))) if w else 0
                order = grouped[d].get(p)
                delta = desired-book[p]
                check(delta == (order["change"] if order else 0), f"quantity at decision {arm} {case} {iso(d)} {p}")
                if not order:
                    continue
                qty = abs(delta)/scale
                near(order["known"], px)
                fill = data[p].get(d, {}).get("fill")
                reason = ("NO_MARK" if not px else "MIN_VOLUME" if qty < vol else
                          "MIN_VALUE" if qty*px < least else "NO_FILL" if not fill else
                          "MIN_AT_FILL" if qty*fill[1] < least else "BUY" if delta > 0 else "SELL")
                check(order["status"] == reason, "minimum or skipped trade")
                if reason in ("BUY", "SELL"):
                    when, price = fill
                    check(d+STEP <= when <= d+4*STEP and iso(when) == order["at"], "fill delay")
                    near(order["price"], price)
                    value = delta/scale*price
                    fee = abs(value)*SCENARIOS[case]
                    near(value, order["value"])
                    near(fee, order["fee"])
                    fees += fee
                    traded += abs(value)
                    cash -= value+fee
                    book[p] += delta
                    check(book[p] >= 0, "inventory")
            check(cash >= 0, "leverage")
        nav = cash
        for p, units in book.items():
            if not units:
                continue
            at = d-DAY if d == end else d
            age = next((j for j in range(8) if at-j*DAY in data[p]), 8)
            if age:
                marks["carried" if age<8 else "zero_mark"] += 1
            if age < 8:
                nav += units/constraints(p)[0]*data[p][at-age*DAY]["close"]
        peak = max(peak, nav)
        draw = 100*(1-nav/peak)
        dd = max(dd, draw)
        if d < end:
            exposures.append(100*(1-cash/nav))
            if (d-start)%WEEK == 0 and not any(steps[d]["weights"][arm].values()):
                residuals.append(nav-cash)
        if case == "standard":
            near(days[i][arm+"_nav"], nav)
            near(days[i][arm+"_cash"], cash)
            near(days[i][arm+"_drawdown"], draw)
            if ((i+1)%7 == 0 and d != end-DAY) or d == end:
                near(weeks[min(i//7, len(weeks)-1)][arm], nav/prev_week-1)
                prev_week = nav
    check(marks == stats["gaps"], "missing marks")
    for x, y in (("final", nav), ("fees", fees), ("cash", cash), ("residual_usd", nav-cash),
                 ("traded", traded), ("max_drawdown_pct", dd), ("mean_exposure_pct", fmean(exposures))):
        near(stats[x], y)
    if case == "standard":
        near(nav, 1000*prod(1+float(w[arm]) for w in weeks))
    return {"cash_target_weeks": len(residuals), "weeks_with_residual": sum(x>1e-8 for x in residuals),
            "max_residual_on_cash_target_usd": max(residuals, default=0.)}


def audit(source, out):
    data, meta = load(source)
    result = json.loads((out/"summary.json").read_text())
    check(result["daily_hash"] == meta["sha256"] and result["rules_hash"] == meta["rules_sha256"], "data")
    check(result["observations"] == 402, "weeks")
    audit = {}
    for name, (a, b) in WINDOWS.items():
        folder = out/name
        start, end = midnight(a), midnight(b)
        part = result["periods"][name]
        steps = {int(epoch(row["at"])): row for row in map(json.loads,
                    (folder/"decisions.jsonl").read_text().splitlines())}
        with (folder/"daily.csv").open() as f:
            days = list(csv.DictReader(f))
        with (folder/"weekly.csv").open() as f:
            weeks = list(csv.DictReader(f))
        check(list(steps) == list(range(start, end, WEEK)) and len(steps) == len(weeks), "calendar")
        check(len(days) == 1+7*len(weeks), "days")
        for (t, row), week in zip(steps.items(), weeks, strict=True):
            check_basket(data, row, t)
            check(row["state"] == week["state"] and week["date"] == iso(t)[:10], "report")
        audit[name] = dict(weeks=len(weeks), days=len(days), accounts=len(SCENARIOS)*len(ARMS))
        for case in SCENARIOS:
            for arm in ARMS:
                metrics = reconcile(folder, data, meta["rules"], steps, start, end, arm, case,
                                    part["cases"][case][arm], days, weeks)
                if arm == "adaptive" and case == "standard":
                    audit[name].update(metrics)
        print(name, audit[name], flush=True)
    (out/"audit.json").write_text(json.dumps(audit, indent=2)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=SOURCE)
    cli.add_argument("--out", type=Path, default=OUT)
    options = cli.parse_args()
    audit(options.source, options.out)
