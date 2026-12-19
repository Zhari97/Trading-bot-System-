"""Exploratory attribution, separate from the frozen decision criteria."""
from __future__ import annotations

import csv
import json
from collections import Counter
from math import isclose, prod
from statistics import fmean

from paper_trading import DAY, epoch, iso
from quant_lab.brake.replay import fill_extension
from quant_lab.evaluate import dump
from quant_lab.regimes.logic import SCENARIOS, midnight
from quant_lab.regimes.sim import STARTING, execute, plan, quote
from quant_lab.selection.logic import MATCHED
from quant_lab.selection.study import arguments, sources


def counterfactual(data, opens, steps, end, arm, waive):
    """Same lots, capital, timing and costs. Change only the 5-unit filter."""
    cash, nav, lots = STARTING, STARTING, {}
    fees, fills, blocked = 0., 0, 0
    fee = SCENARIOS["standard"]
    for t in [*steps,end]:
        goals = steps[t]["weights"][arm] if t < end else {}
        nav = cash+sum(n/1.e8*quote(data,p,t-DAY)[0] for p,n in lots.items())
        orders = plan(data,t,goals,lots,nav,{})
        if waive:
            for row in orders:
                if row["status"] == "MIN_VALUE":
                    row["status"] = "READY"
                row["min_value"] = 0.
        if opens is None:
            cash = execute(data,t,orders,lots,cash,fee)
        else:
            cash = fill_extension(opens,t,orders,lots,cash,fee)
        fees += sum(row.get("fee",0.) for row in orders)
        fills += sum("value" in row for row in orders)
        blocked += sum(row["status"] in ("MIN_AT_FILL","MIN_VALUE") for row in orders)
    residual = sum(n/1.e8*quote(data,p,end-DAY)[0] for p,n in lots.items())
    return dict(net_pct=100*((cash+residual)/STARTING-1), fees=fees, fills=fills,
                blocked=blocked, residual=residual)


def analyse(data, opens, folder, part):
    steps = {int(epoch(row["at"])):row for row in map(json.loads,(folder/"decisions.jsonl").read_text().splitlines())}
    end = midnight(part["end"])
    metrics = {}
    for arm in MATCHED:
        with_floor = counterfactual(data,opens,steps,end,arm,False)
        reference = part["cases"]["standard"][arm]
        for k in ("net_pct","fees","fills"):
            if not isclose(reference[k], with_floor[k], abs_tol=1.e-7):
                raise ValueError(f"Alternate weekly ledger drift {arm} {k}")
        metrics[arm] = {"standard":with_floor, "no_floor":counterfactual(data,opens,steps,end,arm,True)}
    for case in ("standard","no_floor"):
        metrics[case+"_delta_pp"] = metrics["v33"][case]["net_pct"]-metrics["equal"][case]["net_pct"]
    with (folder/"weekly.csv").open() as f:
        weeks = list(csv.DictReader(f))
    best = max(weeks,key=lambda r:float(r["v33"])-float(r["equal"]))
    def excluding(arm):
        return 100*(prod(1+float(w[arm]) for w in weeks if w["date"] != best["date"])-1)
    first = midnight(best["date"])
    leaders = {}
    for arm in ("v33","equal"):
        orders = [row for row in map(json.loads,(folder/f"{arm}_standard.jsonl").read_text().splitlines())
                  if row["day"] == iso(first)]
        sizes = [r["known"]*r["change"]/r["scale"] for r in orders if r["change"]>0]
        leaders[arm] = dict(counts=dict(Counter(r["status"] for r in orders)),
                            min_buy=min(sizes,default=None), max_buy=max(sizes,default=None))
    metrics["best_week"] = dict(date=best["date"], differential_pp=100*(float(best["v33"])-float(best["equal"])),
                                without_week_pp=excluding("v33")-excluding("equal"), orders=leaders)
    signals = list(map(json.loads,(folder/"entries.jsonl").read_text().splitlines()))
    if len(signals)>1:
        top = max(signals,key=lambda r:r["spread"])
        metrics["best_entry"] = dict(**top, other_mean_pp=100*fmean(s["spread"] for s in signals if s != top))
    return metrics


def run(source, aux, fresh, out):
    panels, meta = sources(source,aux,fresh)
    summary = json.loads((out/"summary.json").read_text())
    if summary["sources"] != meta:
        raise ValueError("Mixed data")
    info = {}
    for key,(data,opens,_) in panels.items():
        row = analyse(data,opens,out/key,summary["intervals"][key])
        info[key] = row
        print(key,"V3.3 minus equal with and without floor (pp)",row["standard_delta_pp"],row["no_floor_delta_pp"])
    dump(out/"diagnostic.json",dict(exploratory=True,intervals=info))


if __name__ == "__main__":
    run(**arguments())
