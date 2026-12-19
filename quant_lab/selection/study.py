"""Paired weekly simulation under common constraints. No orders or API calls."""
from __future__ import annotations

import argparse
import csv
import json
from math import isclose
from pathlib import Path

from paper_trading import iso
from quant_lab.brake.capture import AUX, SOURCE, inputs
from quant_lab.brake.replay import replay
from quant_lab.evaluate import dump, paired
from quant_lab.regimes.logic import SCENARIOS, WEEK, midnight
from quant_lab.regimes.study import save_lines
from quant_lab.selection.capture import FOLDER, load
from quant_lab.selection.logic import ARMS, EXT, MATCHED, PERIODS, TOL, common
from quant_lab.selection.metrics import entries, realized_book, risk_gap, timing

OUT = Path("selection-results")
BRAKE = Path(__file__).parents[1]/"brake"
BASELINE = BRAKE/"evidence"/"summary.json"


def sources(source, aux, fresh):
    history, extension, prices, limits, meta = inputs(source,aux)
    if meta != json.loads((BRAKE/"locked.json").read_text()):
        raise ValueError("V3.2 input snapshot changed")
    additional, new_meta = load(fresh)
    panels = {}
    for key,(currency,_,_) in PERIODS.items():
        if key == EXT:
            panels[key] = (extension,prices,limits)
        elif key == "usd_early" or currency == "EUR":
            panels[key] = (additional[currency],None,new_meta["rules"])
        else:
            panels[key] = (history,None,limits)
    return panels, dict(original=meta["original"], extension=meta["extension"],
                        new=new_meta["sha256"], new_rules=new_meta["rules_sha256"])


def verify_legacy(key, case, stats):
    if not key.startswith("usd_") or key == "usd_early":
        return
    original = json.loads(BASELINE.read_text())["intervals"][key[4:]]["cases"][case]["v31"]
    for field in ("final","cash","fees","traded","fills","mean_exposure_pct","max_drawdown_pct"):
        if not isclose(stats[field],original[field],abs_tol=1.e-7):
            raise ValueError("Reference drift "+field)
    if stats["status"] != original["status"]:
        raise ValueError("Order status drift")


def account_steps(steps, arm):
    # Reuse the V3.1 route through the audited V3.2 replay, with no daily alerts.
    return {t:{"weights":{"adaptive":step["weights"][arm]}} for t,step in steps.items()}


def tables(folder, steps, standard, risks):
    with (folder/"weekly.csv").open("w") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["date","regime","eligible","target",*ARMS,*[a+"_risk" for a in MATCHED]])
        for i,(t,s) in enumerate(steps.items()):
            w.writerow([iso(t)[:10],s["state"],len(s["universe"]),s["target"],
                        *(standard[a]["returns"][i] for a in ARMS),*(risks[a][i] for a in MATCHED)])
    with (folder/"daily.csv").open("w") as f:
        w = csv.writer(f,lineterminator="\n")
        fields = ("nav","cash","exposure")
        w.writerow(["date"]+[a+"_"+k for a in ARMS for k in fields])
        for rows in zip(*(standard[a]["daily"] for a in ARMS),strict=True):
            w.writerow([rows[0]["date"],*(r[k] for r in rows for k in fields)])


def compare(key, data, opens, rules, folder):
    currency, initial, last = PERIODS[key]
    start, end = midnight(initial), midnight(last)
    folder.mkdir(exist_ok=True,parents=True)
    steps = {t:common(data,t,currency) for t in range(start,end,WEEK)}
    save_lines(folder/"decisions.jsonl",(dict(at=iso(t), **s) for t,s in steps.items()))
    cases, standard, gaps = {}, {}, {}
    for case in SCENARIOS:
        cases[case] = {}
        risks = {}
        for arm in ARMS:
            r = replay(data,account_steps(steps,arm),{},start,end,"v31",case,rules,opens)
            stats = r["stats"]
            if arm == "legacy":
                verify_legacy(key,case,stats)
            if arm in MATCHED:
                risks[arm] = realized_book(data,steps,r,rules if case == "venue" else {})
            if case == "standard":
                standard[arm] = r
            cases[case][arm] = stats
            save_lines(folder/f"{arm}_{case}.jsonl",r["trades"])
        gaps[case] = risk_gap(steps,risks)
        if gaps[case]["max_target_difference_pp"] > TOL*100:
            raise ValueError("Non-comparable targets")
        if case == "standard":
            tables(folder,steps,standard,risks)
    scores, weeks = entries(data,steps,opens)
    save_lines(folder/"entries.jsonl",weeks)
    vs = {}
    for ref in ("equal","incumbent","legacy","steady"):
        vs[ref] = {case+"_pp": v["v33"]["net_pct"]-v[ref]["net_pct"] for case,v in cases.items()}
        vs[ref]["uncertainty"] = (paired(standard["v33"]["returns"], standard[ref]["returns"])
                                  if key != EXT and ref in MATCHED else None)
    tests = {}
    if key in ("usd_earlier","usd_recent"):
        for case in ("standard","double"):
            row = cases[case]
            tests[case] = row["v33"]["net_pct"] > max(0,row["equal"]["net_pct"],row["incumbent"]["net_pct"])
        tests["drawdown"] = cases["standard"]["v33"]["max_drawdown_pct"] <= cases["standard"]["equal"]["max_drawdown_pct"]
        for ref in ("equal","incumbent"):
            tests["lower_bound_"+ref] = vs[ref]["uncertainty"]["interval95_bp_per_week"][0] > 0
    if key in ("eur_earlier","eur_recent"):
        tests["above_equal"] = vs["equal"]["standard_pp"] > 0
    informative = sum(s["target"] > 0 and len(s["universe"]) > 1 for s in steps.values())
    return dict(currency=currency,start=initial,end=last,weeks=len(steps),informative=informative,
                small_sample=informative<20, timing=timing(steps,standard["steady"]["returns"]),
                entries=scores, risk=gaps, cases=cases, comparisons=vs, criteria=tests)


def run(source, aux, fresh, out):
    panels, meta = sources(source,aux,fresh)
    parts = {}
    for k,data in panels.items():
        part = compare(k,*data,out/k)
        parts[k] = part
        print(k,part["weeks"],"weeks",part["informative"],"informative",part["criteria"],flush=True)
    gates = {k:v["criteria"] for k,v in parts.items() if v["criteria"]}
    if set(gates) != {"usd_earlier","usd_recent","eur_earlier","eur_recent"}:
        raise ValueError("Incomplete decision")
    dump(out/"summary.json",dict(research_only=True, sources=meta, intervals=parts,
                                 qualifies=all(all(v.values()) for v in gates.values())))


def arguments():
    cli = argparse.ArgumentParser()
    for flag,path in (("source",SOURCE),("aux",AUX),("fresh",FOLDER),("out",OUT)):
        cli.add_argument("--"+flag,type=Path,default=path)
    return vars(cli.parse_args())


if __name__ == "__main__":
    run(**arguments())
