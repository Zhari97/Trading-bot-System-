"""Diagnostic on previously used Q1 data. Do not invent historical order books."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from entry_study.benchmark import END, load_prices
from paper_trading import DAY, STEP, iso
from shadow_v2.engine import WINDOW, setup


def diagnose(prices):
    results = {}
    totals = Counter()
    for pair, bars in sorted(prices.items()):
        counts = Counter()
        consecutive = 0
        for i, bar in enumerate(bars):
            if bar["ts"] + STEP + 1 > END - DAY:
                break
            consecutive = consecutive + 1 if i and bar["ts"] == bars[i-1]["ts"] + STEP else 1
            if consecutive < WINDOW:
                continue
            # The frozen input has been normalized, verified and ordered at collection.
            reason, marks = setup(bars[i-WINDOW+1:i+1])
            counts[reason or ("CHECK_ASK" if marks["regime"] == "UP" else "CHECK_BID")] += 1
        results[pair] = dict(counts)
        totals.update(counts)
        print(pair, counts, flush=True)
    return {"period_end_exclusive": iso(END), "mode": "diagnostic_before_book_only",
            "evaluations": sum(totals.values()), "first_reasons": dict(totals),
            "require_l2": totals["CHECK_BID"] + totals["CHECK_ASK"], "by_pair": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    prices, source = load_prices(options.inputs)
    result = diagnose(prices)
    result["input_sha256"] = source["prices_sha256"]
    options.output.write_text(json.dumps(result, indent=2) + "\n")
