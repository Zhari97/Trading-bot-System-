"""Fixed-time, fixed-symbol LONG/SHORT study on independent Kraken prices."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean

from direction_study.capture import START, END, INPUTS
from entry_study.benchmark import distribution, metrics
from entry_study.capture import PAIRS
from kraken_backtest import LOOKBACK, Timeline, simulate, trade
from paper_trading import DAY, STEP, DEFAULTS, account, closed_window, epoch, iso
from trade_plan import costruisci_trade_plan

PRICE_DIGEST = "7bc34be27a08cb4b91ab8ae3fdee2c7b86b031ea4d34fb480e43ae196977960a"
HOURS = (1, 4, 24)
PRIMARY = 4
DRAWS = 9999
SEED = 20261221
BLOCK_SEED = 20261222
SIDES = ("SHORT", "LONG")
ASOF = datetime.fromtimestamp(END, timezone.utc)


def load_prices(path):
    manifest = json.loads((path / "manifest.json").read_text())
    raw = (path / "prices.json").read_bytes()
    if (hashlib.sha256(raw).hexdigest() != PRICE_DIGEST or manifest["prices_sha256"] != PRICE_DIGEST
            or manifest["start"] != iso(START) or manifest["end_exclusive"] != iso(END)):
        raise ValueError("Frozen price snapshot or period changed")
    prices = json.loads(raw)
    if (set(manifest["members"]) != set(PAIRS) or set(prices) - set(PAIRS)
            or any(len(prices.get(p, [])) != manifest["members"][p]["candles"] for p in PAIRS)):
        raise ValueError("Markets differ from the input manifest")
    return prices, manifest


def forward_moves(market, i, emitted):
    """Price change from the first whole bar's open. Never jump across a gap."""
    start, bars, _ = closed_window(emitted, market.bars[i+1:i+2+DAY//STEP], ASOF)
    if start != market.times[i] + 2 * STEP:
        raise ValueError("Signal timestamp off the expected grid")
    moves = {}
    for h in HOURS:
        n = h * 3600 // STEP
        moves[str(h)] = (100 * (bars[n-1]["close"] - bars[0]["open"]) / bars[0]["open"]
                         if len(bars) >= n else None)
    return moves


def paired_plan(market, i, signal):
    """Construct both directions before any outcomes are available to the assignment."""
    ctx = market.ctx.closed_window(i + 1, LOOKBACK)
    paths = {}
    for side in SIDES:
        tp = costruisci_trade_plan({
            "classificazione": {"livello": "FORTE", "direzione": side}, "ctx": ctx,
            "prezzo": signal["price"], "categorie": {k: signal[k] for k in ("trend", "setup", "momentum")},
        })
        if not tp or (signal["direction"] == side and tp != signal["trade_plan"]):
            raise ValueError("Operational plan cannot be reconstructed")
        candidate = dict(signal, direction=side, trade_plan=tp)
        paths[side] = trade(candidate, market.outcome(candidate, ASOF))
    if paths["LONG"]["entry_at"] != paths["SHORT"]["entry_at"]:
        raise ValueError("Direction changed entry time")
    return {"timestamp_utc": signal["timestamp_utc"], "pair": signal["pair"],
            "direction": signal["direction"], "paths": paths,
            "moves_pct": forward_moves(market, i, signal["timestamp_utc"])}


def scan(prices):
    book, coverage, signals, rows = {}, {}, [], []
    for p in PAIRS:
        bars = prices.get(p, [])
        if not bars:
            coverage[p] = {"candles": 0, "evaluations": 0, "plans": 0}
            continue
        market = book[p] = Timeline(bars)
        if market.times[0] < START or market.times[-1] >= END:
            raise ValueError("Bar outside frozen window")
        times, plans = [], 0
        for i, t in enumerate(market.times):
            emitted = t + STEP + 1
            if emitted > END - DAY:
                break
            if market.contiguous[i] < LOOKBACK:
                continue
            times.append(emitted)
            s = market.signal(p, i, iso(emitted))
            if s["paper_eligible"] and s["level"] == "FORTE" and s["trade_plan"]:
                signals.append(s)
                rows.append(paired_plan(market, i, s))
                plans += 1
        coverage[p] = {"candles": len(bars), "evaluations": len(times), "plans": plans,
                       "first_scan": iso(times[0]) if times else None,
                       "last_scan": iso(times[-1]) if times else None}
        print(p, coverage[p], flush=True)
    rows.sort(key=lambda r: (r["timestamp_utc"], r["pair"]))
    if not rows or len({(r["timestamp_utc"], r["pair"]) for r in rows}) != len(rows):
        raise ValueError("Empty or duplicated plans")
    stats = simulate(signals, book, DEFAULTS, START, END)
    identity = account([r["paths"][r["direction"]] for r in rows], DEFAULTS, iso(START),
                       include_records=True)
    if stats["records"] != identity["records"] or stats["net_eur"] != identity["net_eur"]:
        raise ValueError("Original directions must reproduce the operational ledger")
    return rows, coverage, stats


def grouping(rows):
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        groups[row["pair"], row["timestamp_utc"][:7]].append(i)
    return list(groups.values())


def shuffle_sides(sides, groups, rng):
    shuffled = list(sides)
    for group in groups:
        labels = [sides[i] for i in group]
        rng.shuffle(labels)
        for i, label in zip(group, labels):
            shuffled[i] = label
    return shuffled


def expected_long(sides, groups):
    probs = [None] * len(sides)
    for group in groups:
        p = sum(sides[i] == "LONG" for i in group) / len(group)
        for i in group:
            probs[i] = p
    if None in probs:
        raise ValueError("Unassigned direction probabilities")
    return probs


def targets(rows, horizon):
    return [None if (move := r["moves_pct"][str(horizon)]) in (None, 0)
            else ("LONG" if move > 0 else "SHORT") for r in rows]


def assess(rows, sides, probs, horizon):
    target = targets(rows, horizon)
    valid = [i for i, v in enumerate(target) if v is not None]
    if not valid:
        raise ValueError("No complete non-flat outcomes")
    scores = [int(sides[i] == target[i]) for i in valid]
    expected = [probs[i] if target[i] == "LONG" else 1-probs[i] for i in valid]
    signed = [rows[i]["moves_pct"][str(horizon)] * (1 if sides[i] == "LONG" else -1)
              for i in valid]
    detail = {}
    for side in SIDES:
        ids = [i for i in valid if sides[i] == side]
        correct = sum(target[i] == side for i in ids)
        detail[side] = {"n": len(ids), "correct": correct,
                        "accuracy_pct": 100 * correct / len(ids) if ids else None}
    return {"n": len(valid), "correct": sum(scores),
            "flat": sum(r["moves_pct"][str(horizon)] == 0 for r in rows),
            "incomplete": sum(r["moves_pct"][str(horizon)] is None for r in rows),
            "accuracy_pct": 100 * fmean(scores), "random_expected_pct": 100 * fmean(expected),
            "excess_pp": 100 * (fmean(scores) - fmean(expected)),
            "mean_signed_move_pct_nonflat": fmean(signed), "by_side": detail}


def weekly_check(rows, sides, probs, draws=DRAWS):
    """Resample time blocks of excess hits, not individual correlated signals."""
    days = 7 * DAY
    blocks = [[0, 0.0] for _ in range((END - START + days - 1) // days)]
    for row, side, p, wanted in zip(rows, sides, probs, targets(rows, PRIMARY)):
        if wanted is None:
            continue
        index = (int(epoch(row["timestamp_utc"])) - START) // days
        blocks[index][0] += 1
        blocks[index][1] += int(side == wanted) - (p if wanted == "LONG" else 1-p)
    rng = random.Random(BLOCK_SEED)
    values = []
    for _ in range(draws):
        sample = rng.choices(blocks, k=len(blocks))
        n = sum(v[0] for v in sample)
        if n:
            values.append(100 * sum(v[1] for v in sample) / n)
    if not values:
        raise ValueError("No valid resampled observations")
    return {"days_per_block": 7, "seed": BLOCK_SEED, "blocks": len(blocks),
            "nonempty_blocks": sum(n > 0 for n, delta in blocks),
            "excess_pp": distribution(values)}


def portfolio(rows, sides):
    if len(rows) != len(sides):
        raise ValueError("Mismatched assignments")
    # account() copies each potential trade, then re-evaluates overlap, size and fees.
    trades = [r["paths"][side] for r, side in zip(rows, sides)]
    return metrics(account(trades, DEFAULTS, iso(START), include_records=True))


def permutations(rows, sides, groups, observed, actual, output, draws=DRAWS):
    rng = random.Random(SEED)
    truth = {h: targets(rows, h) for h in HOURS}
    controls = []
    for number in range(1, draws+1):
        labels = shuffle_sides(sides, groups, rng)
        record = portfolio(rows, labels)
        for h in HOURS:
            # Missing/flat targets are None, so neither direction can score a point.
            record[f"hits_{h}h"] = sum(x == y for x, y in zip(labels, truth[h]))
        controls.append(record)
        if number == 1:
            (output / "first_assignment.json").write_text(json.dumps(labels) + "\n")
        if number % 2500 == 0:
            print("Permutations", number, flush=True)
    with (output / "controls.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["trial", *controls[0]])
        writer.writeheader()
        writer.writerows({"trial": n, **row} for n, row in enumerate(controls, 1))
    for h in HOURS:
        item = observed[f"{h}h"]
        hits = [r[f"hits_{h}h"] for r in controls]
        count = sum(x >= item["correct"] for x in hits)
        item["control_accuracy_pct"] = distribution([100*x/item["n"] for x in hits])
        item["at_least_as_many_hits"] = count
        item["upper_tail_mc"] = (count+1)/(draws+1)
    count = sum(r["net_eur"] >= actual["net_eur"] for r in controls)
    return {"draws": draws, "seed": SEED, "groups": len(groups),
            "one_sided_groups": sum(len({sides[i] for i in g}) == 1 for g in groups),
            "plans_in_mixed_groups": sum(len(g) for g in groups if len({sides[i] for i in g}) > 1),
            "at_least_as_profitable": count, "net_upper_tail_mc": (count+1)/(draws+1),
            "positive_accounts": sum(r["net_eur"] > 0 for r in controls),
            "portfolios": {k: distribution([row[k] for row in controls]) for k in actual}}


def compare(rows, coverage, stats, manifest, output):
    output.mkdir(exist_ok=True, parents=True)
    sides = [r["direction"] for r in rows]
    groups = grouping(rows)
    probs = expected_long(sides, groups)
    direction = {f"{h}h": assess(rows, sides, probs, h) for h in HOURS}
    week = weekly_check(rows, sides, probs)
    actual = metrics(stats)
    variants = {"bot": actual,
                "inverted": portfolio(rows, ["SHORT" if x == "LONG" else "LONG" for x in sides]),
                "always_long": portfolio(rows, ["LONG"] * len(sides)),
                "always_short": portfolio(rows, ["SHORT"] * len(sides))}
    print("Bot", actual, flush=True)
    with (output / "signals.jsonl").open("w") as file:
        for r in rows:
            file.write(json.dumps(r, sort_keys=True, allow_nan=False) + "\n")
    with (output / "trades.jsonl").open("w") as file:
        for r in stats["records"]:
            file.write(json.dumps(r, sort_keys=True, allow_nan=False) + "\n")
    control = permutations(rows, sides, groups, direction, actual, output)
    primary = direction[f"{PRIMARY}h"]
    result = {
        "protocol": "direction_study/PROTOCOL.md", "commit": os.getenv("GITHUB_SHA"),
        "workflow_run": os.getenv("GITHUB_RUN_ID"), "input": manifest, "coverage": coverage,
        "evaluations": sum(v["evaluations"] for v in coverage.values()),
        "plans": len(rows), "plan_directions": dict(Counter(sides)), "identity_check": True,
        "direction": direction, "primary_hours": PRIMARY, "weekly": week,
        "robust_directional_evidence": primary["upper_tail_mc"] <= .05 and week["excess_pp"]["p025"] > 0,
        "portfolios": variants, "controls": control, "config": DEFAULTS,
        "gross_eur": stats["gross_eur"], "cost_scenarios": stats["cost_scenarios"],
        "contributions": stats["attribution"], "positive_after_costs": actual["net_eur"] > 0,
    }
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print("4h", primary, "weekly", week, flush=True)
    return result


def run(inputs, output):
    prices, manifest = load_prices(inputs)
    return compare(*scan(prices), manifest, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, default=INPUTS)
    parser.add_argument("--output", type=Path, default=Path("direction-results"))
    args = parser.parse_args()
    run(args.inputs, args.output)
