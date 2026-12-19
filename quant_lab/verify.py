"""Reconcile the published decisions, cash flows and series without calling replay."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from math import isclose, prod, sqrt
from pathlib import Path
from statistics import covariance, fmean, median, stdev

from paper_trading import DAY, STEP, epoch, iso
from quant_lab.capture import START, END, INPUTS, load


def check(ok, label):
    if not ok:
        raise ValueError(f"Audit failed: {label}")


def near(a, b):
    check(isclose(float(a), float(b), abs_tol=1e-8, rel_tol=1e-11), f"{a} versus {b}")


def verify_weights(d, markets):
    day = int(epoch(d["at"]))
    series, raw, trend = {}, {}, {}
    for p, rows in markets.items():
        past = [rows.get(day-i*DAY) for i in range(366, 0, -1)]
        if None in past or median(bar["usd"] for bar in past[-30:]) < 1e6:
            check(p not in d["factors"], "coverage")
            continue
        prices = [bar["close"] for bar in past]
        changes = [prices[i]/prices[i-1]-1 for i in range(-60, 0)]
        vol = stdev(changes)*sqrt(365)
        if vol <= 1e-12:
            check(p not in d["factors"], "zero risk")
            continue
        series[p] = changes
        raw[p] = min(.05, .025/vol)
        vote = sum((prices[-1]>prices[i])-(prices[-1]<prices[i]) for i in (-31, -91, -366))
        trend[p] = raw[p]*max(0, vote)/3
        near(d["factors"][p]["vol"], vol)
        near(d["factors"][p]["score"], max(vote/3, 0))
    for arm, desired in (("trend", trend), ("risk", raw)):
        variance = sum(w*u*max(covariance(series[p], series[q]), 0)*365
                       for p, w in desired.items() for q, u in desired.items())
        scale = max(1., sqrt(variance)/.08, sum(desired.values())/.25)
        actual = d["weights"][arm]
        check(set(desired) == set(actual), "universe")
        for p in desired:
            near(actual[p], desired[p]/scale)
        near(d["risk"][arm], sqrt(variance)/scale)
    total = sum(d["weights"]["trend"].values())
    near(total, sum(d["weights"]["matched"].values()))
    for p in raw:
        near(d["weights"]["matched"][p], raw[p]*total/sum(raw.values()))


def audit(folder, inputs):
    markets, source = load(inputs)
    summary = json.loads((folder/"summary.json").read_text())
    check(summary["day_data_sha256"] == source["sha256"], "daily data")
    with (folder/"equity.csv").open() as f:
        curve = list(csv.DictReader(f))
    with (folder/"weekly.csv").open() as f:
        weeks = list(csv.DictReader(f))
    decisions = [json.loads(line) for line in (folder/"weights.jsonl").read_text().splitlines()]
    check(len(curve) == 1275 and len(weeks) == len(decisions) == 182, "calendar")
    for d, w, t in zip(decisions, weeks, range(START, END, 7*DAY), strict=True):
        check(d["at"] == iso(t) and w["week_open"] == iso(t)[:10], "decision date")
        verify_weights(d, markets)
    checks = {}
    for arm in ("trend", "risk", "matched"):
        stats = summary["scenarios"]["standard"][arm]
        tape = [json.loads(x) for x in (folder/(arm+".jsonl")).read_text().splitlines()]
        by_day = defaultdict(dict)
        for t in tape:
            d, p = int(epoch(t["day"])), t["pair"]
            check(START <= d <= END and (d-START) % (7*DAY) == 0 and p not in by_day[d], "trade day")
            by_day[d][p] = t
        check(Counter(t["status"] for t in tape) == stats["executions"], "orders")
        units, marks = Counter(), {}
        cash = nav = peak = 1000.
        fees = worst = 0.
        exposures = []
        for i, row in enumerate(curve):
            day = START+i*DAY
            check(iso(day)[:10] == row["date"], "calendar")
            if i % 7 == 0:
                targets = decisions[i//7]["weights"][arm] if day < END else {}
                for p in markets:
                    target = targets.get(p, 0.)
                    desired = nav*target/markets[p][day-DAY]["close"] if target else 0
                    order = by_day[day].get(p)
                    near(desired-units[p], order["units"] if order else 0.)
                    if not order:
                        continue
                    fill = markets[p].get(day, {}).get("fill")
                    if order["status"] == "NO_FILL":
                        check(not fill, "missed execution")
                        continue
                    t, price = fill
                    check(day+STEP <= t <= day+4*STEP and order["at"] == iso(t), "delayed execution")
                    near(order["price"], price)
                    amount = order["units"]*price
                    cost = .0045*abs(amount)
                    near(order["fee"], cost)
                    cash -= amount+cost
                    fees += cost
                    units[p] += order["units"]
                    check(units[p] >= -1e-10, "no shorts")
                check(cash >= 0, "funding")
            for p in markets:
                if day in markets[p]:
                    marks[p] = markets[p][day]["close"]
            nav = cash+sum(units[p]*px for p, px in marks.items())
            peak = max(peak, nav)
            drawdown = 100*(1-nav/peak)
            worst = max(worst, drawdown)
            near(nav, row[arm+"_equity"])
            near(drawdown, row[arm+"_drawdown_pct"])
            near(100*(1-cash/nav), row[arm+"_exposure_pct"])
            exposures.append(100*(1-cash/nav))
        near(worst, stats["max_drawdown_pct"])
        near(fmean(exposures[:-1]), stats["average_exposure_pct"])
        near(sum(abs(x) for x in units.values()), 0)
        near(cash, stats["final"])
        near(cash, 1000*prod(1+float(w[arm]) for w in weeks))
        near(fees, stats["fees"])
        sizes = [abs(t["value"]) for t in tape if "value" in t]
        near(sum(sizes), stats["traded"])
        checks[arm] = {"fills": len(sizes), "under_1_usd": sum(x<1 for x in sizes),
                       "under_5_usd": sum(x<5 for x in sizes), "median_size_usd": median(sizes)}
    return {"days_per_arm": len(curve), "weeks": len(weeks), "ledger_checks": checks}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--inputs", type=Path, default=INPUTS)
    cli.add_argument("--output", type=Path, default=Path("quant-results"))
    args = cli.parse_args()
    evidence = audit(args.output, args.inputs)
    (args.output/"audit.json").write_text(json.dumps(evidence, indent=2)+"\n")
    print(evidence)
