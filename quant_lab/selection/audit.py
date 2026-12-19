"""Reconcile weekly decisions, matched risks, real lot gaps and the saved ledgers."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from math import sqrt
from statistics import covariance, fmean

from paper_trading import DAY, epoch, iso
from quant_lab.brake.audit import reconcile, rows
from quant_lab.evaluate import dump
from quant_lab.regimes.audit import check_basket, near
from quant_lab.regimes.logic import SCENARIOS, WEEK, decide, midnight
from quant_lab.selection.logic import ARMS, MATCHED, PERIODS
from quant_lab.selection.study import account_steps, arguments, sources


def require(good, label):
    if not good:
        raise ValueError("V3.3 check failed: "+label)


def independently_estimated(data, t, weights):
    samples = {}
    for p,w in weights.items():
        if not w:
            continue
        if not all(d in data[p] for d in range(t-61*DAY,t,DAY)):
            return None
        samples[p] = [data[p][d]["close"]/data[p][d-DAY]["close"]-1 for d in range(t-60*DAY,t,DAY)]
    # Include the diagonal and both orientations, with negative covariances floored.
    return sqrt(365*sum(weights[p]*weights[q]*max(0.,covariance(samples[p],samples[q]))
                        for p in samples for q in samples))


def check_step(data, proxy, t, ccy, step):
    original = decide(proxy,t)
    check_basket(proxy,original,t)
    basket = [p[:-3]+ccy for p in original["universe"]]
    require(step["currency"] == ccy and step["universe"] == basket and
            step["state"] == original["state"],"week, market or regime")
    changes = {p:data[p][t-31*DAY]["close"]/data[p][t-366*DAY]["close"]-1 for p in basket}
    top = sorted(changes,key=lambda p:(-changes[p],p))[:(len(basket)+1)//2]
    require(step["top"] == top and step["momentum"] == changes,"lookback or ranking")
    legacy = {p[:-3]+ccy:v for p,v in original["weights"]["adaptive"].items()}
    require(legacy == step["weights"]["legacy"],"changed V3.1")
    if not basket:
        require(not step["target"] and not any(step["weights"].values()) and
                not any(step["risk"].values()), "empty basket")
        return
    ratios = {"equal":dict.fromkeys(basket,1/len(basket)),
              "v33":{p:float(p in top)/len(top) for p in basket},
              "incumbent":{p:v/(sum(legacy.values()) or 1) for p,v in legacy.items()}}
    vols = {a:independently_estimated(data,t,w) for a,w in ratios.items()}
    caps = {a:min(.08,vols[a]*min(.25,.05/max(w.values()))) if vols[a] else 0. for a,w in ratios.items()}
    expected = min(independently_estimated(data,t,legacy),*caps.values())
    near(step["target"],expected)
    for arm in ARMS:
        goal = step["weights"][arm]
        require(set(goal) == set(basket) and all(0 <= v <= .05000001 for v in goal.values())
                and sum(goal.values()) <= .25000001,"bounds")
        sigma = independently_estimated(data,t,goal)
        near(step["risk"][arm],sigma)
        if arm == "legacy":
            continue
        sigma_target = min(.04,caps["equal"]) if arm == "steady" else expected
        near(sigma,sigma_target)
        shape = ratios["equal" if arm == "steady" else arm]
        for p,w in goal.items():
            near(w,sum(goal.values())*shape[p])


def check_positions(folder, data, steps, days, weeks, arm):
    fills = defaultdict(list)
    for r in rows(folder/f"{arm}_standard.jsonl"):
        if "value" in r:
            fills[int(epoch(r["day"]))].append(r)
    units = Counter()
    unknown = 0
    for i,t in enumerate(steps):
        for r in fills[t]:
            units[r["pair"]] += r["change"]
        nav = float(days[7*i-1][arm+"_nav"]) if i else 1000.
        invested = {p:n for p,n in units.items() if n}
        if any(t-DAY not in data[p] for p in invested):
            risk = None
        else:
            wt = {p:n*data[p][t-DAY]["close"]/(10**8*nav) for p,n in invested.items()}
            risk = independently_estimated(data,t,wt)
        field = weeks[i][arm+"_risk"]
        if risk is None:
            require(field == "", "missing risk estimate")
            unknown += 1
        else:
            near(field,risk)
    return unknown


def check_entries(data, opens, steps, events, metric):
    def price(p,t):
        row = data[p].get(t,{}).get("fill") if opens is None else opens[p].get(t)
        if row:
            require((t+900 <= row[0] <= t+3600 if opens is None else row[0] == t+14400),"entry clock")
            return row[1]
    last, count, spreads = set(), 0, []
    for t,s in steps.items():
        chosen = {p for p,v in s["weights"]["v33"].items() if v}
        entrants, others = chosen-last, set(s["universe"])-chosen
        last = chosen
        if not entrants or not others:
            continue
        marks = {p:[price(p,t),price(p,t+WEEK)] for p in s["universe"]}
        if any(None in pair for pair in marks.values()):
            continue
        event = events[count]
        require(event["date"] == iso(t)[:10] and sorted(entrants) == event["additions"]
                and sorted(others) == event["excluded"], "new entries")
        r = {p:(exit_px*.9955-entry*1.0045)/(entry*1.0045) for p,(entry,exit_px) in marks.items()}
        left, right = (fmean(r[p] for p in subset) for subset in (entrants,others))
        near(event["new_return"],left)
        near(event["excluded_return"],right)
        spreads.append(left-right)
        near(event["spread"],spreads[-1])
        count += 1
    require(count == metric["weeks"] == len(events) and sum(metric["counts"].values()) == len(steps),"coverage")
    if spreads:
        near(metric["spread_pct"],100*fmean(spreads))


def audit(source, aux, fresh, out):
    panels, meta = sources(source,aux,fresh)
    summary = json.loads((out/"summary.json").read_text())
    require(meta == summary["sources"] and summary["research_only"],"data provenance")
    stats = {}
    for key,(data,opens,rules) in panels.items():
        ccy,a,b = PERIODS[key]
        start,end = midnight(a),midnight(b)
        part,folder = summary["intervals"][key],out/key
        proxy = {p[:-3]+"USD":v for p,v in data.items()}
        records = rows(folder/"decisions.jsonl")
        steps = {int(epoch(row["at"])):row for row in records}
        with (folder/"weekly.csv").open() as f:
            weeks = list(csv.DictReader(f))
        with (folder/"daily.csv").open() as f:
            days = list(csv.DictReader(f))
        require(list(steps) == list(range(start,end,WEEK)) and len(steps) == len(records) == len(weeks)
                and len(days) == 1+7*len(weeks),"calendar")
        for (t,row),week in zip(steps.items(),weeks,strict=True):
            check_step(data,proxy,t,ccy,row)
            require(week["date"] == iso(t)[:10] and week["regime"] == row["state"]
                    and int(week["eligible"]) == len(row["universe"]),"weekly row")
            near(week["target"],row["target"])
        check_entries(data,opens,steps,rows(folder/"entries.jsonl"),part["entries"])
        account_count = fills = orders = 0
        unknown = {}
        for arm in ARMS:
            if arm in MATCHED:
                unknown[arm] = check_positions(folder,data,steps,days,weeks,arm)
            expected = account_steps(steps,arm)
            for case in SCENARIOS:
                totals = part["cases"][case][arm]
                reconcile(folder,data,opens,rules,expected,{},start,end,arm,case,totals,days,weeks)
                account_count += 1
                fills += totals["fills"]
                orders += sum(totals["status"].values())
        stats[key] = dict(weeks=len(weeks),accounts=account_count,fills=fills,orders=orders,
                          unmeasured_risk=unknown,entry_weeks=part["entries"]["weeks"])
        print(key,stats[key],flush=True)
    totals = {k:sum(r[k] for r in stats.values()) for k in ("weeks","accounts","orders","fills","entry_weeks")}
    dump(out/"audit.json",dict(intervals=stats,totals=totals))
    print("Total",totals,flush=True)


if __name__ == "__main__":
    audit(**arguments())
