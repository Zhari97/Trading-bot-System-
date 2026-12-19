"""One fixed research run. Never send live orders, alerts or money."""
from __future__ import annotations

import argparse
import csv
import json
from math import isclose
from pathlib import Path

from paper_trading import iso
from quant_lab.brake.capture import AUX, SOURCE, inputs
from quant_lab.brake.metrics import alarms, equal_risk
from quant_lab.brake.replay import replay
from quant_lab.brake.rules import DATES, EXTRA, VARIANTS, calendar
from quant_lab.evaluate import paired
from quant_lab.regimes.logic import SCENARIOS, midnight
from quant_lab.regimes.study import save_lines

OUT = Path("brake-results")
V31 = Path(__file__).parents[1]/"regimes"/"evidence"/"summary.json"


def baseline_check(stats, name, case):
    old = json.loads(V31.read_text())["periods"][name]["cases"][case]["adaptive"]
    for k in ("final", "cash", "residual_usd", "fees", "traded", "fills", "mean_exposure_pct", "max_drawdown_pct"):
        if not isclose(old[k], stats[k], abs_tol=1.e-7):
            raise ValueError(f"V3.1 drift {name} {case} {k}")
    if old["status"] != stats["status"]:
        raise ValueError("V3.1 order counts changed")


def compare(data, opens, rules, name, folder):
    start, end = map(midnight, DATES[name])
    folder.mkdir(exist_ok=True, parents=True)
    steps, signals = calendar(data, start, end)
    cases, first = {}, {}
    for case in SCENARIOS:
        cases[case] = {}
        for variant in VARIANTS:
            r = replay(data, steps, signals, start, end, variant, case, rules, opens)
            cases[case][variant] = r["stats"]
            if name != EXTRA and variant == "v31":
                baseline_check(r["stats"], name, case)
            if case == "standard":
                first[variant] = r
            save_lines(folder/f"{variant}_{case}.jsonl", r["trades"])
    score, events = alarms(data, signals, start, end)
    save_lines(folder/"alarms.jsonl", events)
    save_lines(folder/"decisions.jsonl", (dict(at=iso(d), **s) for d,s in steps.items()))
    with (folder/"weekly.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["date","regime",*VARIANTS])
        for i, (d, row) in enumerate(steps.items()):
            writer.writerow([iso(d)[:10],row["state"],*(first[v]["returns"][i] for v in VARIANTS)])
    with (folder/"daily.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["date","alert"]+[v+"_"+k for v in VARIANTS for k in ("nav","cash","exposure")])
        for days in zip(*(first[v]["daily"] for v in VARIANTS), strict=True):
            writer.writerow([days[0]["date"],int(days[0]["alert"]),
                             *(row[k] for row in days for k in ("nav","cash","exposure"))])
    contrasts = {}
    bench = cases["standard"]
    for v in ("warning", "minimum", "v32"):
        a, b = first[v]["returns"], first["v31"]["returns"]
        contrasts[v] = dict(net_pp=bench[v]["net_pct"]-bench["v31"]["net_pct"],
                            fee_difference_usd=bench[v]["fees"]-bench["v31"]["fees"],
                            equal_risk=equal_risk(a, b), uncertainty=paired(a,b) if name != EXTRA else None)
    tests = {}
    if name != EXTRA:
        c = contrasts["v32"]
        for k in ("standard","double"):
            tests[k] = cases[k]["v32"]["net_pct"] > max(0, cases[k]["v31"]["net_pct"])
        tests["equal_risk"] = bool(c["equal_risk"] and c["equal_risk"]["difference_pp"] > 0)
        tests["fees"] = c["fee_difference_usd"] <= 0
        tests["drawdown"] = bench["v32"]["max_drawdown_pct"] <= bench["v31"]["max_drawdown_pct"]
        tests["lower_bound"] = c["uncertainty"]["interval95_bp_per_week"][0] > 0
    return dict(start=iso(start), end=iso(end), weeks=len(steps), rules="04:00 UTC" if name == EXTRA
                else "00:15-01:00 UTC", signals=score, cases=cases, comparisons=contrasts, criteria=tests)


def run(source, aux, out):
    history, extension, prices4h, rules, meta = inputs(source, aux)
    snapshot = Path(__file__).with_name("locked.json")
    if json.loads(snapshot.read_text()) != meta:
        raise ValueError("Intraday inputs differ from the original study")
    parts = {}
    for name in DATES:
        fresh = name == EXTRA
        r = compare(extension if fresh else history, prices4h if fresh else None, rules, name, out/name)
        parts[name] = r
        print(name, r["weeks"], r["criteria"], flush=True)
    report = {"research_only": True, "source": meta, "intervals": parts,
              "qualifies": all(all(parts[key]["criteria"].values()) for key in ("earlier","recent"))}
    (out/"summary.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=SOURCE)
    cli.add_argument("--aux", type=Path, default=AUX)
    cli.add_argument("--out", type=Path, default=OUT)
    options = cli.parse_args()
    run(options.source, options.aux, options.out)
