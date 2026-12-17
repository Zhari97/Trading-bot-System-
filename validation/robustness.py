"""Fixed 24-month, hourly study. Public archives only, separate virtual accounts."""
import hashlib
import json
import math
import os
import random
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from historical_data import fetch_klines
from historical_engine_runner import replay_timeframe
from market_data_quality import validate_ohlcv
from paper.account import SCENARIOS, number
from paper.report import describe
from research_config import TRADE_PLAN
from research_quality_gate import evaluate

SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
HOUR = timedelta(hours=1)
CAPITAL = 10_000.0
ALLOCATION = TRADE_PLAN["max_account_allocation_pct"]
TRIALS, BLOCK, SEED = 5000, 5, 42


def boundaries(now):
    """Exclusive end at the start of the current UTC month, including leap years."""
    if now.tzinfo is None:
        raise ValueError("Expected timezone-aware date")
    utc = now.astimezone(timezone.utc)
    last = utc.year * 12 + utc.month - 1
    result = []
    for months_ago in (24, 12, 8, 0):
        year, month = divmod(last - months_ago, 12)
        result.append(datetime(year, month + 1, 1, tzinfo=timezone.utc))
    return result


def verify_hours(candles, start, end):
    expected = (end - start) // HOUR
    if not expected or len(candles) != expected:
        raise ValueError(f"Expected {expected} hourly candles, got {len(candles)}")
    quality = validate_ohlcv(candles, now=end, max_age_seconds=3600, interval_seconds=3600)
    if not quality.valid or not quality.fresh:
        raise ValueError(f"Invalid or incomplete series: {quality.errors[:3]}")
    for i, candle in enumerate(candles):
        stamp = start + i * HOUR
        if datetime.fromisoformat(candle["timestamp"]) != stamp:
            raise ValueError(f"Unexpected open time at hour {i}")
        if candle["close_timestamp"] != int((stamp + HOUR).timestamp()) * 1000 - 1:
            raise ValueError(f"Invalid or incomplete close at hour {i}")


def bootstrap(net_pct, trials=TRIALS, block=BLOCK, seed=SEED):
    """Circular block bootstrap of closed OOS trades, with replacement."""
    if trials < 1 or block < 1:
        raise ValueError("Positive trials and block size required")
    n = len(net_pct)
    if n < 2 * block:
        return None
    factors = [1 + number(r) * ALLOCATION / 10_000 for r in net_pct]
    if min(factors) <= 0:
        raise ValueError("Non-positive account value")
    rng = random.Random(seed)
    returns, drawdowns = [], []
    for _ in range(trials):
        equity = peak = 1.0
        drawdown = 0.0
        for offset in range(0, n, block):
            start = rng.randrange(n)
            for j in range(min(block, n - offset)):
                equity *= factors[(start + j) % n]
                peak = max(peak, equity)
                drawdown = max(drawdown, 1 - equity / peak)
        returns.append(100 * (equity - 1))
        drawdowns.append(100 * drawdown)
    returns.sort()
    drawdowns.sort()
    return {
        "trials": trials, "block": block, "seed": seed,
        "negative_paths_pct": 100 * sum(r < 0 for r in returns) / trials,
        "return_pct": {f"p{q}": returns[math.ceil(q * trials / 100) - 1] for q in (5, 50, 95)},
        "drawdown_p95_pct": drawdowns[math.ceil(0.95 * trials) - 1],
    }


def split_records(records, dates):
    """Exclude earlier trades that need candles from a later partition to settle."""
    limits = [(d - dates[0]) // HOUR for d in dates]
    groups = {"train": [], "validation": [], "oos": []}
    excluded = []
    for row in records:
        i = row["candle_index"]
        if not 0 <= i < limits[-1] or row["bars"] < 1 or i + row["bars"] >= limits[-1]:
            raise ValueError("Trade outside the covered period")
        if datetime.fromisoformat(row["timestamp"]) != dates[0] + i * HOUR:
            raise ValueError("Trade timestamp does not match replay index")
        for label, stop in zip(groups, limits[1:]):
            if i < stop:
                if i + row["bars"] >= stop:
                    excluded.append(i)
                else:
                    groups[label].append(dict(row, partition=label))
                break
    return groups, excluded


def study(candles, dates):
    verify_hours(candles, dates[0], dates[-1])
    source = json.dumps(candles, sort_keys=True, separators=(",", ":"), allow_nan=False)
    replay = replay_timeframe(candles, "1h")
    groups, excluded = split_records(replay["records"], dates)
    partitions = {key: describe(rows, ALLOCATION, CAPITAL) for key, rows in groups.items()}
    oos = partitions["oos"]
    return {
        "candles": len(candles), "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "signals": replay["signals"], "excluded_cross_boundary_indices": excluded,
        "partitions": partitions,
        "oos_checks": {name: evaluate(data) for name, data in oos["scenarios"].items()},
        "bootstrap": bootstrap([trade["net_pct"] for trade in oos["base_ledger"]]),
    }


def summarize(report):
    def fmt(x):
        return "n/a" if x is None else f"{x:+.3f}"

    start, _, test, end = [s[:10] for s in report["boundaries_utc"]]
    lines = [
        "### 24 months | 1h | separate simulated accounts",
        f"History [{start}, {end}); final sample [{test}, {end}) UTC.",
        "Closed trades only. Results are historical; prior studies overlap this period.",
        "", "| Pair | Closed | Open | Gross % | Base % | Stress % | Base DD % | Base PF | Check |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for symbol, data in report["markets"].items():
        oos = data["partitions"]["oos"]
        scenarios = oos["scenarios"]
        base = scenarios["base"]
        lines.append(f"| {symbol} | {base['closed']} | {oos['signals'] - base['closed']} | "
                     f"{fmt(scenarios['gross']['return_pct'])} | {fmt(base['return_pct'])} | "
                     f"{fmt(scenarios['stress']['return_pct'])} | {base['max_drawdown_pct']:.3f} | "
                     f"{fmt(base['profit_factor'])} | {data['oos_checks']['base']['status']} |")
    lines.extend(["", "| Pair / side | TP / closed | Mean net trade % | Strength lift pp |",
                  "|---|---:|---:|---:|"])
    for symbol, data in report["markets"].items():
        for side, stats in data["partitions"]["oos"]["sides"].items():
            lines.append(f"| {symbol} {side} | {stats['tp']}/{stats['closed']} | "
                         f"{fmt(stats['mean_base_net_pct'])} | {fmt(stats['tp_lift_pp'])} |")
    lines.extend(["", "Base scenario circular bootstrap. Simulated frequencies, not forecasts.",
                  "", "| Pair | Return P5 % | P50 % | P95 % | DD P95 % | Negative paths % |",
                  "|---|---:|---:|---:|---:|---:|"])
    for symbol, data in report["markets"].items():
        mc = data["bootstrap"]
        if mc is None:
            lines.append(f"| {symbol} | n/a | n/a | n/a | n/a | n/a |")
            continue
        r = mc["return_pct"]
        lines.append(f"| {symbol} | {fmt(r['p5'])} | {fmt(r['p50'])} | {fmt(r['p95'])} | "
                     f"{mc['drawdown_p95_pct']:.3f} | {mc['negative_paths_pct']:.2f} |")
    return "\n".join(lines) + "\n"


def main():
    now = datetime.now(timezone.utc)
    dates = boundaries(now)
    report = {
        "research_only": True, "execution": "offline_replay", "timeframe": "1h",
        "generated_at": now.isoformat(), "commit": os.getenv("GITHUB_SHA"),
        "boundaries_utc": [d.isoformat() for d in dates],
        "costs_pct": {name: asdict(model) for name, model in SCENARIOS.items()},
        "capital_per_partition": CAPITAL, "allocation_pct": ALLOCATION,
        "source": "Binance spot archives", "markets": {},
    }
    for symbol in SYMBOLS:
        rows = fetch_klines(symbol, "1h", dates[0], dates[-1])
        result = study(rows, dates)
        report["markets"][symbol] = result
        print(f"{symbol} verified={len(rows)} signals={result['signals']} "
              f"cross_boundary={len(result['excluded_cross_boundary_indices'])}", flush=True)
    Path("robustness_24m.json").write_text(json.dumps(report, allow_nan=False, indent=2), encoding="utf-8")
    summary = summarize(report)
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(summary, encoding="utf-8")


if __name__ == "__main__":
    main()
