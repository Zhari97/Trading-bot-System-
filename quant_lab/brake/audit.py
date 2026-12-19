"""Rebuild alert dates and all 48 account ledgers from prices and saved tapes."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal
from math import prod
from pathlib import Path
from statistics import fmean, stdev

from paper_trading import DAY, STEP, epoch, iso
from quant_lab.brake.capture import AUX, SOURCE, inputs
from quant_lab.brake.rules import DATES, EXTRA, VARIANTS
from quant_lab.brake.study import OUT
from quant_lab.regimes.audit import check_basket, near
from quant_lab.regimes.logic import BTC, SCENARIOS, WEEK, midnight


def check(ok, label):
    if not ok:
        raise ValueError("V3.2 audit failed: "+label)


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def indicators(data, steps, end, folder, days, scores):
    observed = rows(folder/"alarms.jsonl")
    controls = defaultdict(list)
    alerts = {}
    missing = 0
    for monday, step in steps.items():
        basket = step["universe"]
        if not any(step["weights"]["adaptive"].values()):
            continue
        for offset in range(7):
            t = monday+offset*DAY
            above = {}
            for p in set(basket) | {BTC}:
                closes = [data[p][d]["close"] for d in range(t-20*DAY, t, DAY) if d in data[p]]
                if len(closes) == 20:
                    above[p] = closes[-1]-fmean(closes)
            if set(above) != set(basket) | {BTC}:
                missing += 1
                continue
            future = [data[BTC][d]["close"] for d in range(t, min(t+WEEK, end), DAY) if d in data[BTC]]
            last = data[BTC][t-DAY]["close"]
            hits = [i for i, x in enumerate(future, 1) if x <= last*.95]
            hit = bool(hits) if len(future) == 7 else None
            key = step["state"], offset
            n = sum(above[p] > 0 for p in basket)
            if above[BTC] < 0 and n*10 <= 3*len(basket):
                event = observed[len(alerts)]
                check(event["date"] == iso(t)[:10] and (event["regime"],event["weekday"]) == key, "alert date")
                near(event["feature"]["breadth"], n/len(basket))
                if hit is None:
                    check(event["outcome"] is None, "censoring")
                else:
                    check(event["outcome"]["hit"] == hit, "outcome")
                    check(event["outcome"]["days"] == next(iter(hits), None), "time to fall")
                    near(event["outcome"]["worst_pct"], (min(future)/last-1)*100)
                alerts[t] = hit
                break
            if hit is not None:
                controls[key].append(hit)
    check(len(alerts) == len(observed) == scores["alerts"], "alert count")
    check(scores["hits"] == sum(x is True for x in alerts.values()), "hits")
    check(scores["false_alerts"] == sum(x is False for x in alerts.values()), "false positives")
    check(scores["missing_input"] == missing, "data gaps")
    check(scores["unresolved"] == sum(x is None for x in alerts.values()), "unresolved")
    check([r["date"] for r in days if int(r["alert"])] == [iso(d)[:10] for d in alerts], "day flags")
    matches, outcomes = [], []
    for row in observed:
        control = controls[row["regime"], row["weekday"]]
        check(row["control_days"] == len(control), "matched controls")
        if control:
            near(row["control_hit_rate"], fmean(control))
            if row["outcome"]:
                matches.append(fmean(control))
                outcomes.append(row["outcome"]["hit"])
    check(len(matches) == scores["valid"]-scores["no_control"], "number matched")
    if matches:
        near(100*fmean(matches), scores["reference_hit_pct"])
        near(100*fmean(outcomes), scores["matched_hit_pct"])
    return alerts


def reconcile(folder, data, opens, rules, steps, alerts, start, end, arm, case, stats, days, weeks):
    grouped = defaultdict(dict)
    counts, marks, book = Counter(), Counter(), Counter()
    for row in rows(folder/f"{arm}_{case}.jsonl"):
        d, p = int(epoch(row["day"])), row["pair"]
        check(start <= d <= end and (d-start)%DAY == 0 and p not in grouped[d], "order calendar")
        grouped[d][p] = row
        counts[row["status"]] += 1
    check(counts == stats["status"], "status count")
    check(counts["BUY"]+counts["SELL"] == stats["fills"], "fills")
    cash = peak = nav = prev_week = 1000.
    fees = dd = traded = 0.
    exposures, returns, before = [], [], {}

    def constraints(p):
        r = rules.get(p, {}) if case == "venue" else {}
        return 10**min(8, int(r.get("lot_decimals", 8))), float(r.get("ordermin", 0)), max(5., float(r.get("costmin", 0)))

    for i, d in enumerate(range(start, end+DAY, DAY)):
        monday = (i%7 == 0)
        if monday and case == "standard" and arm == "v31" and d < end:
            before[d] = (nav, cash, {p: n for p,n in book.items() if n})
        cut = arm in {"warning", "v32"} and d in alerts
        targets = steps[d]["weights"]["adaptive"] if monday and d < end else {}
        queue = []
        for p in sorted(set(book) | set(targets) | set(grouped[d])):
            scale, vol, least = constraints(p)
            px = next((data[p][d-k*DAY]["close"] for k in range(1, 9) if d-k*DAY in data[p]), 0.)
            w = targets.get(p, 0.)*(.5 if cut else 1.)
            desired = int(Decimal(f"{nav:.6f}")*Decimal(str(w))*scale/Decimal(str(px))) if w else 0
            delta = desired-book[p] if monday else -(book[p]//2) if cut else 0
            order = grouped[d].get(p)
            check(delta == (order["change"] if order else 0), f"quantity {arm} {case} {iso(d)} {p}")
            if not order:
                continue
            check(delta != 0 and order["scale"] == scale, "empty order or wrong scale")
            qty = abs(delta)/scale
            near(order["known"], px)
            fill = data[p].get(d, {}).get("fill") if opens is None else opens[p].get(d)
            small = arm in {"minimum", "v32"} and delta > 0 and px*delta/scale < .01*nav
            reason = ("NO_MARK" if not px else "MIN_VOLUME" if qty < vol else
                      "MIN_VALUE" if qty*px < least else "BUY_BUFFER" if small else
                      "NO_FILL" if not fill else "MIN_AT_FILL" if qty*fill[1] < least else None)
            if reason:
                check(order["status"] == reason and "fee" not in order and "value" not in order, "skipped trade")
            else:
                when, price = fill
                valid = d+STEP <= when <= d+4*STEP and not when%STEP if opens is None else when == d+14400
                check(valid and iso(when) == order["at"], "fill delay")
                near(order["price"], price)
                queue.append((when, delta>0, p, delta, delta/scale*price, order))
        for _, buy, p, delta, value, order in sorted(queue):
            fee = abs(value)*SCENARIOS[case]
            if cash < value+fee:
                check(order["status"] == "NO_CASH", "cash check")
                continue
            check(order["status"] == ("BUY" if buy else "SELL"), "trade direction")
            near(value, order["value"])
            near(fee, order["fee"])
            fees += fee
            traded += abs(value)
            cash -= value+fee
            book[p] += delta
            check(cash >= 0 and book[p] >= 0, "inventory or leverage")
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
        dd = max(dd, 100*(1-nav/peak))
        if d < end:
            exposures.append(100*(1-cash/nav))
        if case == "standard":
            check(days[i]["date"] == iso(d)[:10], "daily date")
            near(days[i][arm+"_nav"], nav)
            near(days[i][arm+"_cash"], cash)
            near(days[i][arm+"_exposure"], 100*(1-cash/nav))
        if ((i+1)%7 == 0 and d != end-DAY) or d == end:
            returns.append(nav/prev_week-1)
            prev_week = nav
            if case == "standard":
                near(weeks[len(returns)-1][arm], returns[-1])
    check(marks == stats["marks"], "missing marks")
    near(nav, 1000*prod(1+r for r in returns))
    for x, y in (("final", nav), ("fees", fees), ("cash", cash), ("residual_usd", nav-cash),
                 ("traded", traded), ("max_drawdown_pct", dd), ("mean_exposure_pct", fmean(exposures)),
                 ("net_pct", nav/10-100), ("annual_vol_pct", 100*stdev(returns)*52**.5)):
        near(stats[x], y)
    return before


def isolated(data, opens, before, steps, alerts, days, start):
    """Exploratory only. Reset to the audited V3.1 book before each alert week."""
    from quant_lab.brake.replay import fill_extension
    from quant_lab.brake.rules import prepare
    from quant_lab.regimes.sim import execute, quote
    results = defaultdict(list)
    for t, hit in alerts.items():
        if hit is None:
            continue
        monday = t-(t-start)%WEEK
        initial, baseline_cash, original = before[monday]
        sunday = monday+6*DAY
        values = []
        for enabled in (False, True):
            book, nav, cash = original.copy(), initial, baseline_cash
            for d in range(monday, sunday+DAY, DAY):
                target = steps[d]["weights"]["adaptive"] if d == monday else None
                orders = prepare(data, d, target, enabled and d == t, False, book, nav, {})
                if opens is None:
                    cash = execute(data, d, orders, book, cash, SCENARIOS["standard"])
                else:
                    cash = fill_extension(opens, d, orders, book, cash, SCENARIOS["standard"])
                nav = cash+sum(n/1.e8*quote(data,p,d)[0] for p,n in book.items())
            values.append(nav)
        near(values[0], days[(sunday-start)//DAY]["v31_nav"])
        results["hit" if hit else "false"].append(10000*(values[1]-values[0])/initial)
    return {k: {"count":len(v), "mean_delta_bp_to_sunday": fmean(v),
                "better":sum(x>1.e-7 for x in v), "unchanged":sum(abs(x)<=1.e-7 for x in v),
                "worse":sum(x< -1.e-7 for x in v)} for k,v in results.items()}


def audit(source, aux, out):
    history, extension, prices, rules, meta = inputs(source, aux)
    result = json.loads((out/"summary.json").read_text())
    check(meta == result["source"] == json.loads(Path(__file__).with_name("locked.json").read_text()), "inputs")
    records = {}
    for name, (a, b) in DATES.items():
        folder = out/name
        data, opens = (extension, prices) if name == EXTRA else (history, None)
        start, end = midnight(a), midnight(b)
        part = result["intervals"][name]
        steps = {int(epoch(row["at"])): row for row in rows(folder/"decisions.jsonl")}
        with (folder/"daily.csv").open() as f:
            days = list(csv.DictReader(f))
        with (folder/"weekly.csv").open() as f:
            weeks = list(csv.DictReader(f))
        check(list(steps) == list(range(start, end, WEEK)) and len(steps) == len(weeks), "calendar")
        check(len(days) == 1+7*len(weeks), "days")
        for (t, row), week in zip(steps.items(), weeks, strict=True):
            check_basket(data, row, t)
            check(row["state"] == week["regime"] and week["date"] == iso(t)[:10], "report")
        alerts = indicators(data, steps, end, folder, days, part["signals"])
        records[name] = dict(weeks=len(weeks), days=len(days), accounts=0, orders=0, fills=0)
        for case in SCENARIOS:
            for arm in VARIANTS:
                stats = part["cases"][case][arm]
                before = reconcile(folder, data, opens, rules, steps, alerts, start, end, arm, case, stats, days, weeks)
                records[name]["accounts"] += 1
                records[name]["orders"] += sum(stats["status"].values())
                records[name]["fills"] += stats["fills"]
                if before:
                    records[name]["isolated_alerts"] = isolated(data, opens, before, steps, alerts, days, start)
        print(name, records[name], flush=True)
    (out/"audit.json").write_text(json.dumps(records, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=SOURCE)
    cli.add_argument("--aux", type=Path, default=AUX)
    cli.add_argument("--out", type=Path, default=OUT)
    options = cli.parse_args()
    audit(options.source, options.aux, options.out)
