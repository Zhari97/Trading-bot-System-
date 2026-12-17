"""BTCUSDT 1h diagnostics on existing replay entries. No selection or tuning."""
import argparse
import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from paper.account import PaperAccount, SCENARIOS, strength
from research_quality_gate import evaluate
from research_score_analysis import analyze_records

PARTITIONS = ("train", "validation", "oos")
SIDES = ("LONG", "SHORT")


def metrics(trades):
    n = len(trades)
    wins = sum(r["outcome"] == "TP" for r in trades)
    gross = sum(r["gross_pct"] for r in trades)
    return {
        "closed": n, "tp": wins, "tp_rate_pct": 100 * wins / n if n else None,
        "mean_gross_pct": gross / n if n else None,
        "mean_base_net_pct": sum(r["net_pct"] for r in trades) / n if n else None,
    }


def compare(trades):
    """Fixed bands using the existing 80 cutoff, never fitted to outcomes."""
    lower = metrics([r for r in trades if r["strength"] < 80])
    upper = metrics([r for r in trades if r["strength"] >= 80])
    lift = None
    if lower["closed"] and upper["closed"]:
        lift = upper["tp_rate_pct"] - lower["tp_rate_pct"]
    return {**metrics(trades), "below_80": lower, "at_least_80": upper,
            "tp_lift_pp": lift}


def simulate(rows, allocation, scenario, initial):
    account = PaperAccount(initial, allocation, scenario)
    peak = initial
    drawdown = profit = loss = 0.0
    for row in rows:
        index = row["candle_index"]
        account.enter(index, row["direction"], row["entry"], row["stop_loss"], row["take_profit"])
        if row["outcome"] == "OPEN":
            # Do not realize the last quote or permit another overlapping trade.
            continue
        if type(row["bars"]) is not int or row["bars"] < 1:
            raise ValueError("Invalid holding period")
        event = account.settle(index + row["bars"], row["outcome"], row["exit"])
        event.update(timestamp=row["timestamp"], regime=row["regime"],
                     score=row["score"], strength=strength(row["score"], row["direction"]))
        profit += max(event["pnl"], 0)
        loss += max(-event["pnl"], 0)
        peak = max(peak, account.balance)
        drawdown = max(drawdown, 100 * (peak - account.balance) / peak)
    closed = len(account.ledger)
    result = {
        "closed": closed, "initial": initial, "balance": account.balance,
        "return_pct": 100 * (account.balance / initial - 1),
        "max_drawdown_pct": drawdown, "profit_factor": profit / loss if loss else None,
        "expectancy_pct": sum(t["net_pct"] for t in account.ledger) / closed if closed else None,
        "open_position": asdict(account.position) if account.position else None,
    }
    return result, account.ledger


def describe(rows, allocation, initial):
    scenarios = {}
    for name in SCENARIOS:
        scenarios[name], ledger = simulate(rows, allocation, name, initial)
        if name == "base":
            trades = ledger
    by_side = {}
    for side in SIDES:
        selected = [r for r in trades if r["direction"] == side]
        regimes = {regime: compare([r for r in selected if r["regime"] == regime])
                   for regime in sorted({r["regime"] for r in selected})}
        by_side[side] = {**compare(selected), "by_regime": regimes}
    return {"signals": len(rows), "scenarios": scenarios, "sides": by_side,
            "base_ledger": trades}


def build_report(payload, initial=10_000.0):
    if payload["symbol"] != "BTCUSDT":
        raise ValueError("Expected BTCUSDT")
    hourly = payload["timeframes"]["1h"]
    rows = hourly["records"]
    if not rows or len(rows) != hourly["signals"]:
        raise ValueError("Incomplete 1h replay")
    allocation = payload["allocation_pct"]
    previous_time = None
    previous_index = -1
    previous_partition = 0
    for row in rows:
        stamp = datetime.fromisoformat(row["timestamp"])
        part = PARTITIONS.index(row["partition"])
        if stamp.tzinfo is None or (previous_time is not None and stamp <= previous_time):
            raise ValueError("Non-chronological timestamps")
        if row["candle_index"] <= previous_index or part < previous_partition:
            raise ValueError("Non-chronological replay")
        if row["timeframe"] != "1h" or row["allocation_pct"] != allocation:
            raise ValueError("Inconsistent source data")
        if strength(row["score"], row["direction"]) < 70:
            raise ValueError("Expected a FORTE replay")
        previous_time, previous_index, previous_partition = stamp, row["candle_index"], part

    partitions = {}
    for part in PARTITIONS:
        selected = [r for r in rows if r["partition"] == part]
        result = describe(selected, allocation, initial)
        if len(result["base_ledger"]) != hourly[part]["closed"]:
            raise ValueError(f"Closed count mismatch for {part}")
        partitions[part] = result
    oos = partitions["oos"]
    legacy = analyze_records(rows)["stability"]["oos_high_minus_low_win_rate_pp"]
    return {
        "research_only": True, "execution": "offline_replay", "symbol": payload["symbol"],
        "timeframe": "1h", "generated_at": payload["generated_at"], "allocation_pct": allocation,
        "costs_pct": {name: asdict(model) for name, model in SCENARIOS.items()},
        "method": "LONG score, SHORT 100-score; compare [70,80) to [80,100] within each side",
        "limitations": "Synthetic shorts; no financing, gap fills or intrabar drawdown. Realized PnL only.",
        "legacy_raw_oos_lift_pp": legacy, "partitions": partitions,
        "oos_checks": {k: evaluate(v) for k, v in oos["scenarios"].items()},
    }


def summary(report):
    def fmt(x):
        return "n/a" if x is None else f"{x:+.3f}"

    oos = report["partitions"]["oos"]
    lines = [
        "### BTCUSDT 1h | virtual account, out of sample",
        f"Replay {report['generated_at']}. Closed trades only. Open: "
        f"{oos['signals'] - len(oos['base_ledger'])}.",
        "Synthetic shorts, no financing. Fees, spread and slippage are scenarios.",
        "", "| Scenario | Round trip % | Balance | Return % | Max DD % | Check |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, stats in oos["scenarios"].items():
        cost = SCENARIOS[name].round_trip_cost_pct()
        lines.append(f"| {name} | {cost:.2f} | {stats['balance']:.2f} | "
                     f"{fmt(stats['return_pct'])} | {stats['max_drawdown_pct']:.3f} | "
                     f"{report['oos_checks'][name]['status']} |")
    lines.extend([
        "", "Strength = score for LONG and 100 - score for SHORT. Descriptive only.",
        "", "| Side / regime | Closed | TP 70-<80 | TP 80-100 | Lift pp | Mean net % (base) |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for side, data in oos["sides"].items():
        for label, group in [(side, data), *data["by_regime"].items()]:
            low, high = group["below_80"], group["at_least_80"]
            lines.append(f"| {label} | {group['closed']} | {low['tp']}/{low['closed']} | "
                         f"{high['tp']}/{high['closed']} | {fmt(group['tp_lift_pp'])} | "
                         f"{fmt(group['mean_base_net_pct'])} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("backtest_results.json"))
    parser.add_argument("--output", type=Path, default=Path("paper_1h.json"))
    parser.add_argument("--initial", type=float, default=10_000.0)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Use a separate output file")
    result = build_report(json.loads(args.input.read_text(encoding="utf-8")), args.initial)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    text = summary(result)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as handle:
            handle.write(text)


if __name__ == "__main__":
    main()
