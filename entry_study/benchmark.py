"""Frozen Kraken Q1 timing study. No orders, alerts, parameter search or live writes."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from statistics import fmean, median, quantiles

from entry_study.capture import INPUTS, PAIRS, QUARTER
from kraken_backtest import LOOKBACK, Timeline, simulate, trade
from paper_trading import CLOSED, DAY, DEFAULTS, STEP, account, epoch, iso
from trade_plan import costruisci_trade_plan

START = int(epoch("2026-01-01T00:00:00Z"))
END = int(epoch("2026-04-01T00:00:00Z"))
DRAWS = 4999
DESIGNS = {"same_day_4h": 20261219, "same_month_clock": 20261220}
ARCHIVE = "9e0e2d35fcacb0281951ebd5863ec118fd1c30f551b22470021ffcd8c5e49ff4"
PRICES = "e582ce3543f6e144b34fbdc649f775a042e4a550d5d1768b3ee4b44f9f6d73a5"


def load_prices(path):
    manifest = json.loads((path / "manifest.json").read_text())
    raw = (path / "prices.json").read_bytes()
    if (manifest["quarter"] != QUARTER or manifest["archive_sha256"] != ARCHIVE
            or manifest["prices_sha256"] != PRICES or hashlib.sha256(raw).hexdigest() != PRICES):
        raise ValueError("Source changed since the protocol was frozen")
    prices = json.loads(raw)
    if set(prices) != set(PAIRS) or manifest["bar_counts"] != {p: len(v) for p, v in prices.items()}:
        raise ValueError("Markets or candle counts differ")
    return prices, manifest


def scan(prices):
    book, slots, plans, coverage = {}, defaultdict(dict), defaultdict(list), {}
    for pair, bars in sorted(prices.items()):
        market = book[pair] = Timeline(bars)
        if market.times[0] < START or market.times[-1] >= END:
            raise ValueError("Candle outside Q1")
        counts = Counter()
        for i, t in enumerate(market.times):
            emitted = t + STEP + 1
            if emitted > END - DAY:
                break
            if market.contiguous[i] < LOOKBACK:
                continue
            s = market.signal(pair, i, iso(emitted))
            counts[s["level"]] += 1
            slots[emitted][pair] = (i, s)
            if s["paper_eligible"] and s["level"] == "FORTE" and s["trade_plan"]:
                plans[emitted].append((pair, s["direction"]))
        if not counts:
            raise ValueError(f"No complete windows for {pair}")
        coverage[pair] = {"candles": len(bars), "first_bar": iso(market.times[0]),
                          "last_bar": iso(market.times[-1]), "evaluations": sum(counts.values()),
                          "classes": dict(counts)}
        print(pair, coverage[pair], flush=True)
    if not plans:
        raise ValueError("No eligible plans to compare")
    return book, slots, {t: tuple(v) for t, v in plans.items()}, coverage


def stratum(timestamp, markets, design):
    if design == "same_day_4h":
        period = (timestamp // (4 * 3600),)
    elif design == "same_month_clock":
        dt = datetime.fromtimestamp(timestamp, timezone.utc)
        period = (dt.year, dt.month, dt.hour, dt.minute)
    else:
        raise ValueError(design)
    return period, tuple(sorted(markets))


def groups_for(slots, plans, design):
    """Match only on time and markets with sufficient past data, never on future fills."""
    pools = defaultdict(list)
    for t, markets in sorted(slots.items()):
        pools[stratum(t, markets, design)].append(t)
    blocks = []
    for possible in pools.values():
        occupied = tuple(t for t in possible if t in plans)
        if occupied:
            blocks.append((occupied, tuple(possible)))
    if sum(len(src) for src, pool in blocks) != len(plans):
        raise ValueError("Some observed plans are outside the opportunity set")
    return blocks


def assign(blocks, rng):
    # Sampling without replacement is the restriction of a uniform permutation
    # to the occupied times. All simultaneous plans move together.
    for src, pool in blocks:
        yield from zip(src, rng.sample(pool, len(src)))


def resolver(book, slots):
    asof = datetime.fromtimestamp(END, timezone.utc)

    @lru_cache(maxsize=None)
    def resolve(t, pair, side):
        # Only the timing changes. Use this new bar's trailing volatility and price.
        i, observed = slots[t][pair]
        market = book[pair]
        if side not in ("LONG", "SHORT") or market.times[i] + STEP + 1 != t:
            raise ValueError("Invalid control decision")
        ctx = market.ctx.closed_window(i + 1, LOOKBACK)
        plan = costruisci_trade_plan({
            "classificazione": {"livello": "FORTE", "direzione": side},
            "prezzo": observed["price"], "ctx": ctx,
            "categorie": {k: observed[k] for k in ("trend", "setup", "momentum")},
        })
        if not plan or (observed["paper_eligible"] and observed["direction"] == side
                        and plan != observed["trade_plan"]):
            raise ValueError("Trade-plan rules diverged")
        s = dict(observed, direction=side, trade_plan=plan)
        return trade(s, market.outcome(s, asof))

    return resolve


def metrics(stats):
    closed = [r for r in stats["records"] if r["status"] in CLOSED]
    if len(closed) != stats["closed"] or stats["plans"] != len(stats["records"]):
        raise ValueError("Missing or duplicate plans")
    if any(r["status"] in {"OPEN", "PENDING", "INVALID"} for r in stats["records"]):
        raise ValueError("Unexpected unfinished plan")
    values = {"return_pct": 100 * stats["net_eur"] / stats["initial_eur"],
              "net_eur": stats["net_eur"], "balance_eur": stats["balance_eur"],
              "costs_eur": stats["costs_eur"], "closed": stats["closed"],
              "wins": stats["wins"], "win_rate_pct": stats["win_rate_pct"],
              "profit_factor": stats["profit_factor"], "max_drawdown_pct": stats["max_drawdown_pct"],
              "mean_net_pct_per_close": fmean(t["net_pct"] for t in closed) if closed else None,
              "mean_gross_pct_per_close": fmean(t["gross_pct"] for t in closed) if closed else None}
    for status in ("NO_FILL", "SKIPPED", "SL", "TP", "TIMEOUT", "AMBIGUOUS", "DATA_GAP"):
        values[status] = stats["counts"].get(status, 0)
    return values


def distribution(values):
    sample = [v for v in values if v is not None]
    if not sample:
        return None
    if len(sample) == 1:
        low = high = sample[0]
    else:
        cutoffs = quantiles(sample, n=40, method="inclusive")
        low, high = cutoffs[0], cutoffs[-1]
    return {"n": len(sample), "p025": low, "median": median(sample), "p975": high}


def summarize(real, draws):
    if not draws:
        raise ValueError("No control portfolios")
    distributions = {k: distribution([row[k] for row in draws]) for k in real}
    better_or_equal = sum(row["net_eur"] >= real["net_eur"] for row in draws)
    return {"draws": len(draws), "at_least_as_good_as_bot": better_or_equal,
            "positive_accounts": sum(row["net_eur"] > 0 for row in draws),
            "upper_tail_mc": (1 + better_or_equal) / (1 + len(draws)),
            "bot_minus_median_pp": real["return_pct"] - distributions["return_pct"]["median"],
            "distributions": distributions}


def experiment(slots, plans, resolve, design, seed, actual, output, draws=DRAWS):
    blocks = groups_for(slots, plans, design)
    options = Counter(len(pool) for src, pool in blocks for t in src for _ in plans[t])
    if sum(options.values()) != actual["plans"] or options[1] == actual["plans"]:
        raise ValueError("No matched variation or plan loss")
    rng = random.Random(seed)
    realized = metrics(actual)
    controls = []
    example = []
    for trial in range(draws):
        trades = []
        for source, dest in assign(blocks, rng):
            for pair, side in plans[source]:
                tr = resolve(dest, pair, side)
                trades.append(tr)
                if trial == 0:
                    example.append({"pair": pair, "direction": side, "original": iso(source),
                                    "assigned": iso(dest), "key": tr["key"]})
        if len(trades) != actual["plans"] or len({t["key"] for t in trades}) != len(trades):
            raise ValueError("Permutation changed the number of unique plans")
        # account copies each row. Overlaps, sizes and fees must be re-evaluated in time order.
        control = account(trades, DEFAULTS, iso(START), include_records=True)
        controls.append(metrics(control))
    with (output / (design + ".csv")).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["trial", *realized])
        writer.writeheader()
        writer.writerows({"trial": i, **row} for i, row in enumerate(controls, start=1))
    (output / (design + "_example.json")).write_text(json.dumps(example, indent=2))
    result = summarize(realized, controls)
    result.update(seed=seed, strata=len(blocks), candidate_counts_by_plan=dict(sorted(options.items())))
    return result


def compare(book, slots, plans, coverage, manifest, output):
    output.mkdir(exist_ok=True, parents=True)
    observed = [slots[t][p][1] for t in sorted(plans) for p, side in plans[t]]
    actual = simulate(observed, book, DEFAULTS, START, END)
    resolve = resolver(book, slots)
    # Exact identity permutation must reproduce every operational trade, even skipped ones.
    identity = [resolve(t, p, side) for t in sorted(plans) for p, side in plans[t]]
    same = account(identity, DEFAULTS, iso(START), include_records=True)
    if actual["records"] != same["records"] or actual["net_eur"] != same["net_eur"]:
        raise ValueError("Identity permutation differs from standard replay")
    real = metrics(actual)
    print("Bot", actual["plans"], real, flush=True)
    with (output / "bot_plans.jsonl").open("w") as stream:
        for record in actual["records"]:
            stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
    report = {
        "protocol": "entry_study/PROTOCOL.md", "commit": os.getenv("GITHUB_SHA"),
        "workflow_run": os.getenv("GITHUB_RUN_ID"), "start": iso(START), "end_exclusive": iso(END),
        "data": manifest, "coverage": coverage, "config": DEFAULTS, "identity_check": True,
        "evaluations": sum(v["evaluations"] for v in coverage.values()),
        "signal_times": len(plans), "bot": {"plans": actual["plans"], **real,
        "gross_eur": actual["gross_eur"], "cost_scenarios": actual["cost_scenarios"],
        "contributions": actual["attribution"]}, "controls": {},
    }
    for design, seed in DESIGNS.items():
        result = experiment(slots, plans, resolve, design, seed, actual, output)
        report["controls"][design] = result
        print(design, result["distributions"]["return_pct"], result["upper_tail_mc"], flush=True)
    report["timing_threshold_met"] = report["controls"]["same_day_4h"]["upper_tail_mc"] <= .05
    report["positive_after_costs"] = real["net_eur"] > 0
    (output / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


def run(inputs, output):
    prices, manifest = load_prices(inputs)
    return compare(*scan(prices), manifest, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, default=INPUTS)
    parser.add_argument("--output", type=Path, default=Path("entry-results"))
    args = parser.parse_args()
    run(args.inputs, args.output)
