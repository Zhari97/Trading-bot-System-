"""One fixed experiment. Compare weekly net returns on the same calendar."""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path
from statistics import fmean, quantiles

from paper_trading import iso
from quant_lab.capture import INPUTS, START, END, load
from quant_lab.model import ARMS
from quant_lab.replay import FEE, WEEK, replay, schedule

DRAWS = 4999
BLOCK = 4
SEED = 20261223
INPUT_HASH = "45e80c96ef80a8efb8d3dee619cbc1c68e337416ae2b8b56bd0673a18c7692ea"


def paired(a, b):
    delta = [10000*(x-y) for x, y in zip(a, b, strict=True)]
    n = len(delta)
    rng = random.Random(SEED)
    values = []
    for _ in range(DRAWS):
        offsets = [rng.randrange(n) for _ in range((n+BLOCK-1)//BLOCK)]
        values.append(sum(delta[(offsets[k//BLOCK]+k%BLOCK) % n] for k in range(n))/n)
    q = quantiles(values, n=40, method="inclusive")
    return {"mean_excess_bp_per_week": fmean(delta), "interval95_bp_per_week": [q[0], q[-1]],
            "draws": DRAWS, "block_weeks": BLOCK, "seed": SEED}


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False)+"\n")


def lines(path, values):
    with path.open("w") as f:
        for obj in values:
            f.write(json.dumps(obj, separators=(",", ":"), allow_nan=False)+"\n")


def evaluate(path, output):
    data, meta = load(path)
    if meta["sha256"] != INPUT_HASH:
        raise ValueError("This is not the fixed daily dataset")
    decisions = schedule(data)
    output.mkdir(exist_ok=True, parents=True)
    lines(output/"weights.jsonl", (dict(at=iso(t), **row) for t, row in decisions.items()))
    coverage = {p: dict(Counter(d["reasons"][p] for d in decisions.values())) for p in data}
    scenarios, base = {}, {}
    for case, multiplier in [("standard", 1), ("zero", 0), ("double", 2)]:
        scenarios[case] = {}
        for arm in ARMS:
            result = replay(data, decisions, arm, FEE*multiplier)
            scenarios[case][arm] = result["summary"]
            if case == "standard":
                base[arm] = result
                lines(output/(arm+".jsonl"), result["trades"])
    stats = scenarios["standard"]
    comparisons = {}
    for arm in ("risk", "matched"):
        delta = paired(base["trend"]["weekly"], base[arm]["weekly"])
        delta["net_difference_pp"] = stats["trend"]["net_pct"]-stats[arm]["net_pct"]
        comparisons[arm] = delta
    criteria = {
        "positive": stats["trend"]["net_pct"] > 0,
        "above_both": all(v["net_difference_pp"] > 0 for v in comparisons.values()),
        "drawdown": stats["trend"]["max_drawdown_pct"] <= stats["risk"]["max_drawdown_pct"],
        "both_lower_bounds_positive": all(v["interval95_bp_per_week"][0] > 0
                                          for v in comparisons.values()),
    }
    summary = {"mode": "offline_research", "start": iso(START), "liquidation": iso(END),
               "weeks": len(decisions), "day_data_sha256": meta["sha256"], "by_market": coverage,
               "one_way_fee": FEE, "scenarios": scenarios, "comparisons": comparisons,
               "criteria": criteria, "eligible_for_further_study": all(criteria.values())}
    dump(output/"summary.json", summary)
    with (output/"equity.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["date"]+[a+"_"+k for a in ARMS for k in ("equity", "exposure_pct", "drawdown_pct")])
        for rows in zip(*(base[arm]["curve"] for arm in ARMS), strict=True):
            w.writerow([rows[0]["date"]]+[row[k] for row in rows
                                           for k in ("equity", "exposure_pct", "drawdown_pct")])
    with (output/"weekly.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["week_open", *ARMS])
        for i, rows in enumerate(zip(*(base[arm]["weekly"] for arm in ARMS), strict=True)):
            w.writerow([iso(START+i*WEEK)[:10], *rows])
    print("Weeks", len(decisions), "criteria", criteria, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--inputs", type=Path, default=INPUTS)
    cli.add_argument("--output", type=Path, default=Path("quant-results"))
    args = cli.parse_args()
    evaluate(args.inputs, args.output)
