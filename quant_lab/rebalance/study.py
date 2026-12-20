"""Fixed two-by-two comparison on frozen V3.4 data, with matched weekly risk."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import fmean

from paper_trading import iso
from quant_lab.evaluate import dump, paired
from quant_lab.rebalance.replay import account
from quant_lab.rebalance.rules import POLICIES, REFERENCES
from quant_lab.regimes.audit import near
from quant_lab.regimes.logic import SCENARIOS, WEEK, midnight
from quant_lab.regimes.study import save_lines
from quant_lab.selection.logic import PERIODS, EXT
from quant_lab.selection.study import sources
from quant_lab.sizing.logic import CAPITALS, decision
from quant_lab.sizing.study import arguments as previous_arguments, OUT as OLD, PRIMARY

V34 = Path(__file__).parents[1]/"sizing"/"evidence"
OUT = Path("rebalance-results")


def arguments():
    args = previous_arguments()
    if args["out"]==OLD:
        args["out"] = OUT
    return args


def reconcile(ref, result, series, policy, normal):
    for k,value in result["stats"].items():
        if k in ref:
            near(ref[k],value)
    if normal:
        arm = REFERENCES[policy]
        for saved,x,r in zip(series,result["returns"],result["actions"][:-1],strict=True):
            near(saved[arm],x)
            if r["risk"] is None:
                if saved[arm+"_risk"] != "":
                    raise ValueError("Missing previously available estimate")
            else:
                near(saved[arm+"_risk"],r["risk"])


def compare(steps, accounts):
    differences = []
    both = missing = 0
    for step, a, b in zip(steps.values(),accounts["wait"]["actions"][:-1],accounts["trim"]["actions"][:-1],strict=True):
        if not step["budget"]:
            continue
        x,y = a["risk"],b["risk"]
        if x is None or y is None:
            missing += 1
        else:
            both += int(x>0 and y>0)
            differences.append(100*abs(x-y))
    gains = {a:v["stats"]["net_pct"] for a,v in accounts.items()}
    return dict(both=both,missing=missing,gap_pp=fmean(differences) if differences else None,
                wait_minus_trim_pp=gains["wait"]-gains["trim"],
                full_minus_trim_only_pp=gains["full"]-gains["trim_only"],
                guard_on_full_pp=gains["wait"]-gains["full"],guard_on_trim_pp=gains["trim"]-gains["trim_only"])


def criteria(stats, comparisons, ci):
    normal = comparisons["standard"]
    gates = dict(both_active=normal["both"]>=20,comparable=normal["missing"]==0 and
                 normal["gap_pp"] is not None and normal["gap_pp"]<=.5)
    for a,b in (("wait","trim"),("trim","wait")):
        gates[a] = {case:row[a]["net_pct"]>max(0.,row[b]["net_pct"]) for case,row in stats.items()}
        gates[a]["drawdown"] = stats["standard"][a]["max_drawdown_pct"]<=stats["standard"][b]["max_drawdown_pct"]
        lo,hi = ci["interval95_bp_per_week"]
        gates[a]["interval"] = lo>0 if a=="wait" else hi<0
    return gates


def write_csv(path, rows):
    with path.open("w") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(source,aux,fresh,out):
    inputs, meta = sources(source,aux,fresh)
    if meta!=json.loads((V34/"checks.json").read_text())["sources"]:
        raise ValueError("Changed inputs")
    with (V34/"accounts.csv").open() as f:
        reference = {(r["interval"],int(r["capital"]),r["scenario"],r["arm"]):r for r in csv.DictReader(f)}
    out.mkdir(exist_ok=True,parents=True)
    records, checks, primary = [], {}, []
    for key,(data,opens,rules) in inputs.items():
        ccy,a,b = PERIODS[key]
        start,end = midnight(a),midnight(b)
        steps = {t:decision(data,t,ccy) for t in range(start,end,WEEK)}
        with (V34/(key+".csv")).open() as f:
            saved = list(csv.DictReader(f))
        folder = out/key
        folder.mkdir(exist_ok=True)
        checks[key] = {}
        cache,weekly = {},[]
        for capital in CAPITALS:
            series = [r for r in saved if int(r["capital"])==capital]
            stats, comparisons, standard = {}, {}, {}
            for case in SCENARIOS:
                results = {}
                for policy in POLICIES:
                    r = account(data,opens,rules,steps,cache,start,end,capital,case,policy)
                    if policy in REFERENCES:
                        reconcile(reference[key,capital,case,REFERENCES[policy]],r,series,policy,case=="standard")
                    results[policy] = r
                    records.append(dict(window=key,capital=capital,scenario=case,policy=policy,**r["stats"]))
                    save_lines(folder/f"{capital}_{case}_{policy}.jsonl",r["actions"])
                comparisons[case] = compare(steps,results)
                stats[case] = {p:v["stats"] for p,v in results.items()}
                if case=="standard":
                    standard = results
            for i,(t,s) in enumerate(steps.items()):
                row = dict(date=iso(t)[:10],capital=capital,budget=s["budget"])
                for p,r in standard.items():
                    row[p] = r["returns"][i]
                    row[p+"_risk"] = r["actions"][i]["risk"]
                weekly.append(row)
            ci = paired(standard["wait"]["returns"],standard["trim"]["returns"]) if key!=EXT else None
            gates = {}
            if key in PRIMARY and capital!=100:
                gates = criteria(stats,comparisons,ci)
                primary.append(gates)
            checks[key][str(capital)] = dict(scenarios=comparisons,interval=ci,criteria=gates)
        write_csv(folder/"weekly.csv",weekly)
        print(key,len(steps),"weeks, 18 reference accounts verified",flush=True)
    if len(primary)!=8 or len(records)!=288:
        raise ValueError("Missing portfolios")
    verdict = {p:all(g["both_active"] and g["comparable"] and all(g[p].values()) for g in primary)
               for p in ("wait","trim")}
    write_csv(out/"accounts.csv",records)
    dump(out/"summary.json",dict(research_only=True,preferred=verdict,sources=meta,results=checks))
    print("Preferred",verdict)


if __name__=="__main__":
    run(**arguments())
