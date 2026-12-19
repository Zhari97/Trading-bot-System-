"""Prespecified regime study, independently restarted accounts in each interval."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import fmean

from paper_trading import iso
from quant_lab.evaluate import paired
from quant_lab.regimes.capture import SOURCE, load
from quant_lab.regimes.logic import ARMS, SCENARIOS, WEEK, WINDOWS, decide, midnight
from quant_lab.regimes.sim import simulate

OUT = Path("regime-results")
STATES = ("up", "mixed", "down", "stress", "missing")


def save_lines(path, rows):
    with path.open("w") as f:
        for record in rows:
            f.write(json.dumps(record, separators=(",", ":"), allow_nan=False)+"\n")


def compare(data, rules, start, end, folder):
    folder.mkdir(exist_ok=True, parents=True)
    steps = {t: decide(data, t) for t in range(start, end, WEEK)}
    save_lines(folder/"decisions.jsonl", (dict(at=iso(t), **s) for t, s in steps.items()))
    stats, standard, contributions = {}, {}, {}
    for case in SCENARIOS:
        stats[case] = {}
        for arm in ARMS:
            result = simulate(data, steps, start, end, arm, case, rules)
            stats[case][arm] = result["stats"]
            if case == "standard":
                standard[arm] = result
            save_lines(folder/f"{arm}_{case}.jsonl", result["trades"])
    weekly = {arm: r["weekly"] for arm, r in standard.items()}
    for state in STATES:
        idx = [i for i, d in enumerate(steps.values()) if d["state"] == state]
        if idx:
            contributions[state] = {arm: 10000*fmean(weekly[arm][i] for i in idx) for arm in ARMS}
    with (folder/"weekly.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["date", "state", "eligible", "target", *ARMS])
        for i, (t, d) in enumerate(steps.items()):
            writer.writerow([iso(t)[:10], d["state"], len(d["universe"]),
                             sum(d["weights"]["adaptive"].values()), *(weekly[a][i] for a in ARMS)])
    with (folder/"daily.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["date"]+[a+"_"+k for a in ARMS for k in ("nav", "cash", "drawdown")])
        for rows in zip(*(standard[a]["daily"] for a in ARMS), strict=True):
            writer.writerow([rows[0]["date"]]+[d[k] for d in rows for k in ("nav", "cash", "drawdown")])
    cmp, base = {}, stats["standard"]
    for a in ARMS[1:]:
        cmp[a] = paired(weekly["adaptive"], weekly[a])
        cmp[a]["net_pp"] = base["adaptive"]["net_pct"]-base[a]["net_pct"]
    criteria = dict(positive_net=base["adaptive"]["net_pct"] > 0,
                    positive_double=stats["double"]["adaptive"]["net_pct"] > 0,
                    beats_three=all(cmp[a]["net_pp"] > 0 for a in ["half", "regime", "v30"]),
                    drawdown=base["adaptive"]["max_drawdown_pct"] <= base["half"]["max_drawdown_pct"],
                    lower_bounds=all(cmp[a]["interval95_bp_per_week"][0] > 0 for a in ["half", "regime"]))
    frequency = Counter(p for s in steps.values() for p in s["universe"])
    return dict(start=iso(start), end=iso(end), weeks=len(steps), markets=dict(frequency),
                states=dict(Counter(d["state"] for d in steps.values())), avg_weekly_bp=contributions,
                cases=stats, comparisons=cmp, criteria=criteria, passes=all(criteria.values()))


def run(source, out):
    data, meta = load(source)
    locked = json.loads(Path(__file__).with_name("locked.json").read_text())
    if meta["sha256"] != locked["sha256"] or meta["rules_sha256"] != locked["rules_sha256"]:
        raise ValueError("Unexpected daily data or venue snapshot. Never silently mix vintages.")
    parts = {}
    for name, (a, b) in WINDOWS.items():
        result = compare(data, meta["rules"], midnight(a), midnight(b), out/name)
        parts[name] = result
        print(name, result["weeks"], result["states"], result["criteria"], flush=True)
    report = {"mode": "retrospective", "observations": sum(r["weeks"] for r in parts.values()),
              "daily_hash": meta["sha256"], "rules_hash": meta["rules_sha256"],
              "periods": parts, "eligible_for_further_study": all(parts[k]["passes"]
                                                               for k in ("earlier", "recent"))}
    (out/"summary.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    (out/"manifest.json").write_bytes((source/"manifest.json").read_bytes())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=SOURCE)
    cli.add_argument("--out", type=Path, default=OUT)
    options = cli.parse_args()
    run(options.source, options.out)
