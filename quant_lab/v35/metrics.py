"""Metriche settimanali da usare allo stesso modo per V3.4 e V3.5 (tasso privo di rischio zero)."""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from statistics import fmean, stdev


def summarize(returns):
    if len(returns) < 2:
        raise ValueError("servono almeno due settimane")
    mean, deviation = fmean(returns), stdev(returns)
    downside = math.sqrt(sum(min(r, 0.0) ** 2 for r in returns) / len(returns))
    gains = sum(r for r in returns if r > 0)
    losses = -sum(r for r in returns if r < 0)
    active = [r for r in returns if r]
    equity = peak = 1.0
    drawdown = 0.0
    for r in returns:
        equity *= 1 + r
        peak = max(peak, equity)
        drawdown = max(drawdown, 1 - equity / peak)
    return {
        "weeks": len(returns),
        "net_pct": (equity - 1) * 100,
        "sharpe": mean / deviation * math.sqrt(52) if deviation else None,
        "sortino": mean / downside * math.sqrt(52) if downside else None,
        "profit_factor_weekly": gains / losses if losses else None,
        "win_rate_weekly_pct": 100 * sum(r > 0 for r in active) / len(active) if active else None,
        "expectancy_weekly_bp": mean * 1e4,
        # Su valori di fine settimana: puo' essere inferiore al calo giornaliero.
        "max_drawdown_weekly_pct": drawdown * 100,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--arm", default="v34")
    parser.add_argument("--capital", default="1000")
    args = parser.parse_args()
    with args.csv.open() as handle:
        rows = [float(r[args.arm]) for r in csv.DictReader(handle) if r["capital"] == args.capital]
    for name, value in summarize(rows).items():
        print(f"{name:28} {value if value is None else round(value, 3)}")


if __name__ == "__main__":
    main()
