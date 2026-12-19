"""Frozen V3.4 experiment. All historic windows, independent starting balances."""
from __future__ import annotations

import csv
import json
from math import isclose
from pathlib import Path
from statistics import fmean

from paper_trading import iso
from quant_lab.evaluate import dump, paired
from quant_lab.regimes.logic import SCENARIOS, WEEK, midnight
from quant_lab.regimes.study import save_lines
from quant_lab.selection.logic import PERIODS, EXT
from quant_lab.selection.study import arguments as previous_arguments, sources
from quant_lab.sizing.engine import replay
from quant_lab.sizing.logic import ARMS, CAPITALS, MANAGED, decision

OUT = Path("sizing-results")
REFERENCE = Path(__file__).parents[1]/"selection"/"evidence"/"summary.json"
PRIMARY = ("usd_earlier","usd_recent","eur_earlier","eur_recent")


def arguments():
    args = previous_arguments()
    if args["out"] == Path("selection-results"):
        args["out"] = OUT
    return args


def gap(steps, left, right):
    pairs, missing, both, mismatch = [], 0, 0, 0
    for s,a,b in zip(steps.values(),left["actions"],right["actions"]):
        if not s["budget"]:
            continue
        if a["risk"] is None or b["risk"] is None:
            missing += 1
            continue
        pairs.append(100*abs(a["risk"]-b["risk"]))
        both += int(a["risk"]>0 and b["risk"]>0)
        mismatch += int(set(a["target"]) != set(b["target"]))
    return dict(observed=len(pairs),missing=missing,both=both,unlike_baskets=mismatch,
                mean_pp=fmean(pairs) if pairs else None,max_pp=max(pairs,default=None))


def tests(key, capital, cases, risk, comparisons):
    if key not in PRIMARY or capital == 100:
        return {}
    standard = cases["standard"]
    if key.startswith("eur_"):
        return {"confirmation":standard["v34"]["net_pct"]>max(standard[a]["net_pct"] for a in ("equal","raw_vol"))}
    gates = dict(depth=risk["both"]>=20, comparable=(risk["missing"]==0 and risk["mean_pp"] is not None
                                                   and risk["mean_pp"]<=.5),
                 drawdown=standard["v34"]["max_drawdown_pct"]<=standard["equal"]["max_drawdown_pct"])
    for case in ("standard","double"):
        members = cases[case]
        gates[case] = members["v34"]["net_pct"]>max(0.,*(members[a]["net_pct"] for a in ("equal","raw_vol","legacy")))
    for a in ("equal","raw_vol"):
        gates["lower_bound_"+a] = comparisons[a]["interval95_bp_per_week"][0] > 0
    return gates


def check_legacy(ref, actual):
    for k in ("final","cash","max_drawdown_pct","fees","fills","mean_exposure_pct","traded"):
        if not isclose(ref[k],actual[k],abs_tol=1.e-7):
            raise ValueError(f"V3.1 drift {k}")
    if ref["status"] != actual["status"]:
        raise ValueError("V3.1 order history changed")


def evaluate(key, inputs, out, ref):
    data,opens,rules = inputs
    currency,a,b = PERIODS[key]
    start,end = midnight(a),midnight(b)
    folder = out/key
    folder.mkdir(exist_ok=True,parents=True)
    steps = {t:decision(data,t,currency) for t in range(start,end,WEEK)}
    save_lines(folder/"decisions.jsonl",(dict(at=iso(t),**row) for t,row in steps.items()))
    caches,accounts = {},{}
    with (folder/"weekly.csv").open("w") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["capital","date","state","budget",*ARMS,*[a+"_risk" for a in ARMS],
                         "v34_basket","equal_basket"])
        for capital in CAPITALS:
            cases,stats,risks = {},{},{}
            for case in SCENARIOS:
                results = {}
                for arm in ARMS:
                    r = replay(data,opens,rules,steps,caches,start,end,capital,case,arm)
                    if capital == 1000 and arm == "legacy":
                        check_legacy(ref["cases"][case]["legacy"],r["stats"])
                    (folder/f"{capital}_{case}_{arm}.json").write_text(json.dumps(r,separators=(",",":"),allow_nan=False))
                    results[arm] = r
                cases[case] = {a:v["stats"] for a,v in results.items()}
                risks[case] = dict(managed=gap(steps,results["v34"],results["equal"]),
                                   raw=gap(steps,results["raw_vol"],results["raw_equal"]))
                if case=="standard":
                    stats = results
            for i,(t,s) in enumerate(steps.items()):
                writer.writerow([capital,iso(t)[:10],s["state"],s["budget"],
                                *(stats[a]["returns"][i] for a in ARMS),
                                *(stats[a]["actions"][i]["risk"] for a in ARMS),
                                *(len(stats[a]["actions"][i]["target"]) for a in MANAGED)])
            comparisons = {a:paired(stats["v34"]["returns"],stats[a]["returns"])
                           for a in ("equal","raw_vol")} if key != EXT else {}
            criteria = tests(key,capital,cases,risks["standard"]["managed"],comparisons)
            accounts[str(capital)] = dict(cases=cases,risks=risks,comparisons=comparisons,criteria=criteria)
    return dict(currency=currency,weeks=len(steps),start=a,end=b,accounts=accounts)


def run(source, aux, fresh, out):
    panels, meta = sources(source,aux,fresh)
    ref = json.loads(REFERENCE.read_text())
    if meta != ref["sources"]:
        raise ValueError("Study input identity changed")
    parts = {}
    for key,panel in panels.items():
        parts[key] = evaluate(key,panel,out,ref["intervals"][key])
        print(key,"reconciled",parts[key]["weeks"],"weeks",flush=True)
    gates = [a["criteria"] for p in parts.values() for a in p["accounts"].values() if a["criteria"]]
    if len(gates) != 8:
        raise ValueError("Missing tests")
    dump(out/"summary.json",dict(research_only=True, sources=meta, intervals=parts,
                                 qualifies=all(all(t.values()) for t in gates)))


if __name__ == "__main__":
    run(**arguments())
