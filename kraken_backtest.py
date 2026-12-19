"""Operational 15m replay. No production writes, exchange orders or Telegram calls."""
from __future__ import annotations

import argparse
import json
import math
import os
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from kraken_data import ROOT, QUARTERS
from paper_trading import DAY, STEP, CLOSED, account, closed_window, epoch, iso, read_events, resolve_plan
from signal_engine import ContestoMercato
from signal_engine_replay_adapter import analyze_production_context
from signal_timing_guard import alert_gate, candle_is_closed, paper_eligible

START = int(epoch("2026-04-01T00:00:00Z"))
END = int(epoch("2026-10-01T00:00:00Z"))
SPLIT = END - 61 * DAY
LOOKBACK = 720


class Timeline:
    """Immutable market inputs, with price access separated from decision time."""
    def __init__(self, bars):
        self.bars = bars
        self.times = [b["ts"] for b in bars]
        if not bars or self.times != sorted(set(self.times)) or any(t % STEP for t in self.times):
            raise ValueError("Empty, duplicate, off-grid or unsorted candle timestamps")
        self.ctx = ContestoMercato(bars)
        self.contiguous = []
        for i, t in enumerate(self.times):
            connected = i and t - self.times[i-1] == STEP
            self.contiguous.append(self.contiguous[-1] + 1 if connected else 1)

    def signal(self, pair, i, emitted, last=None, lookback=LOOKBACK):
        t = self.times[i]
        opened = datetime.fromtimestamp(t, timezone.utc)
        now = datetime.fromisoformat(emitted)
        if not candle_is_closed(opened, STEP // 60, now).accepted:
            raise ValueError("Attempt to score a forming candle")
        size = min(self.contiguous[i], lookback)
        if size < 60:
            raise ValueError("Insufficient contiguous history")
        ctx = self.ctx.closed_window(i + 1, size)
        a = analyze_production_context(ctx, pair)
        decision, duplicate = alert_gate(pair, opened, a, last)
        plan = a.get("trade_plan")
        c = a["classificazione"]
        return {"timestamp_utc": emitted, "signal_candle_utc": iso(t), "pair": pair,
                "direction": c["direzione"], "level": c["livello"], "score": a["score"],
                "confluence": a["confluenza"], "price": a["prezzo"], "trade_plan": plan,
                "trend": a["categorie"]["trend"], "setup": a["categorie"]["setup"],
                "momentum": a["categorie"]["momentum"], "counter_trend": bool(c.get("controtrend")),
                "paper_eligible": paper_eligible(a, plan, decision, duplicate)}

    def outcome(self, signal, asof):
        # Resolve only the forward slice; the shared simulator decides eligibility
        # of the opening print, hits, gaps, ambiguous bars and the 24-hour exit.
        lo = bisect_left(self.times, epoch(signal["timestamp_utc"]))
        window = closed_window(signal["timestamp_utc"], self.bars[lo:lo + DAY // STEP], asof)
        return resolve_plan(signal, *window)


def key(s):
    return s["pair"] + "/" + s["signal_candle_utc"]


def trade(s, result):
    return dict(result, key=key(s), pair=s["pair"], direction=s["direction"],
                timestamp_utc=s["timestamp_utc"], trade_plan=s["trade_plan"])


def attribution(records):
    """Contributions at actual simulated sizes. Never reallocate the capital."""
    closed = [t for t in records if t["status"] in CLOSED]
    def totals(rows):
        turnover = sum(t["notional_eur"] for t in rows)
        gross = sum(t["notional_eur"] * t["gross_pct"] / 100 for t in rows)
        net = sum(t["notional_eur"] * t["net_pct"] / 100 for t in rows)
        return {"closed": len(rows), "gross_eur": round(gross, 6), "net_eur": round(net, 6),
                "entry_notional_eur": round(turnover, 6),
                "weighted_gross_pct": 100 * gross / turnover if turnover else None}
    out = {"all": totals(closed)}
    for field in ("pair", "direction", "status"):
        out[field] = {k: totals([t for t in closed if t[field] == k])
                      for k in sorted({t[field] for t in closed})}
    return out


def stopped_paths(records, book):
    """Descriptive follow-up only, after the account has been settled.

    Start at the next bar to avoid inferring the order of intrabar extremes.
    Stop at the original 24-hour deadline and exclude missing or empty tails.
    """
    times, complete, targets = [], 0, 0
    for r in records:
        if r["status"] != "SL":
            continue
        at, entered = epoch(r["exit_at"]), epoch(r["entry_at"])
        times.append((at - entered) / 60)
        deadline = entered + DAY
        market = book[r["pair"]]
        left, right = bisect_left(market.times, at), bisect_left(market.times, deadline)
        if left == right or (right - left) * STEP != deadline - at:
            continue
        complete += 1
        target = r["trade_plan"]["take_profit"]
        bars = market.bars[left:right]
        if r["direction"] == "LONG":
            targets += any(c["high"] >= target for c in bars)
        else:
            targets += any(c["low"] <= target for c in bars)
    return {"stops": len(times), "median_minutes_to_bar_close": median(times) if times else None,
            "complete_tails": complete, "target_reached_later": targets}


def simulate(signals, book, config, start, end):
    asof = datetime.fromtimestamp(end, timezone.utc)
    unique = {}
    for s in sorted(signals, key=lambda a: a["timestamp_utc"]):
        if (s["paper_eligible"] and s["level"] == "FORTE" and s["trade_plan"]
                and start <= epoch(s["timestamp_utc"]) <= end - DAY):
            unique.setdefault(key(s), s)
    trades = [trade(s, book[s["pair"]].outcome(s, asof)) for s in unique.values()]
    stats = account(trades, config, iso(start), include_records=True)
    stats["end_exclusive"] = iso(end)
    stats["return_pct"] = 100 * stats["net_eur"] / stats["initial_eur"]
    stats["attribution"] = attribution(stats["records"])
    stats["after_stop"] = stopped_paths(stats["records"], book)
    stats["gross_eur"] = stats["attribution"]["all"]["gross_eur"]
    if not math.isclose(stats["gross_eur"] - stats["costs_eur"], stats["net_eur"], abs_tol=0.000002):
        raise ValueError("Inconsistent gross, costs and net totals")
    # Re-size from the evolving balance in each scenario, keeping the decisions fixed.
    # These are hypothetical costs. Never modify the configuration of the paper ledger.
    stats["cost_scenarios"] = []
    for scale in (0, 0.5, 1):
        trial = dict(config, costs={k: v * scale for k, v in config["costs"].items()})
        result = stats if scale == 1 else account(trades, trial, iso(start))
        stats["cost_scenarios"].append({
            "cost_pct": result["cost_pct"], "net_eur": result["net_eur"],
            "balance_eur": result["balance_eur"], "closed": result["closed"],
            "return_pct": 100 * result["net_eur"] / result["initial_eur"]})
    return stats


def archive_replay(raw, config):
    """Fixed basket, no inferred historical rankings. Gaps restart the warm-up."""
    book, coverage, signals = {}, {}, []
    for pair, bars in sorted(raw.items()):
        if not bars:
            raise ValueError(f"No historical bars for {pair}")
        market = book[pair] = Timeline(bars)
        if market.times[0] < START or market.times[-1] >= END:
            raise ValueError("Unexpected archive date")
        counts = Counter()
        for i, ts in enumerate(market.times):
            if market.contiguous[i] < LOOKBACK:
                continue
            # The live job runs a little after close. Any positive delay under
            # 15 minutes leads to the same next full execution candle.
            emitted = iso(ts + STEP + 1)
            if ts + STEP + 1 > END - DAY:
                break
            s = market.signal(pair, i, emitted)
            counts[s["level"]] += 1
            if s["paper_eligible"]:
                signals.append(s)
        coverage[pair] = {"candles": len(bars), "missing": (END - START) // STEP - len(bars),
                          "scans": sum(counts.values()), "classes": dict(counts)}
        if not counts:
            raise ValueError(f"No complete decision windows for {pair}")
        print(pair, coverage[pair], flush=True)
    full = simulate(signals, book, config, START, END)
    records = full.pop("records")
    holdout = simulate(signals, book, config, SPLIT, END)
    holdout.pop("records")
    return {"coverage": coverage, "full": full, "last_61_days": holdout}, records


def equivalent(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(equivalent(v, b[k]) for k, v in a.items())
    if isinstance(a, (float, int)) and isinstance(b, (float, int)):
        return math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-9)
    return a == b


def compare_live(root, events):
    """Rebuild decisions from candles, never using stored outcomes to pick entries."""
    saved = json.loads((root / "summary.json").read_text())
    asof = datetime.fromisoformat(saved["evaluated_at_utc"])
    data = json.loads((root / "recent.json").read_text())
    book = {p: Timeline(bars) for p, bars in data.items()}
    scans = [json.loads(line) for line in (root / "signal_outcomes.jsonl").read_text().splitlines()]
    history, errors, expected, actual = [], [], set(), {}
    start = epoch(events[0]["timestamp_utc"])
    fields = ("direction", "level", "score", "price", "confluence", "paper_eligible", "trade_plan",
              "trend", "setup", "momentum", "counter_trend")
    for row in sorted(scans, key=lambda r: r["timestamp_utc"]):
        if epoch(row["timestamp_utc"]) < start:
            continue
        if not row.get("signal_candle_utc") or "paper_eligible" not in row:
            errors.append({"issue": "missing metadata", "at": row["timestamp_utc"]})
            continue
        pair, t = row["pair"], epoch(row["signal_candle_utc"])
        history.append(row)
        if row["paper_eligible"]:
            expected.add(key(row))
        timeline = book[pair]
        i = bisect_left(timeline.times, t)
        if i >= len(timeline.times) or timeline.times[i] != t or timeline.contiguous[i] < 60:
            errors.append({"key": key(row), "issue": "missing history"})
            continue
        calc = timeline.signal(pair, i, row["timestamp_utc"], row.get("previous_alert"),
                               row.get("closed_bar_count") or LOOKBACK)
        diff = [field for field in fields if not equivalent(row[field], calc[field])]
        if diff:
            errors.append({"key": key(row), "fields": diff})
        if calc["paper_eligible"]:
            actual.setdefault(key(calc), calc)

    if not history:
        raise ValueError("No matching live observations")
    # Earlier plans keep their original history. Reprice the entire comparison
    # window, including positions still open at the report time.
    existing = {e["payload"]["key"]: e["payload"] for e in events if e["event_type"] == "PLAN"}
    prior = {e["payload"]["key"]: e["payload"]["result"] for e in events if e["event_type"] == "RESULT"}
    oldest = epoch(history[0]["timestamp_utc"])
    for k, p in existing.items():
        if epoch(p["timestamp_utc"]) >= oldest and k not in actual:
            errors.append({"key": k, "issue": "missing plan"})
    trades = []
    for k, plan in {**existing, **actual}.items():
        if k not in existing:
            errors.append({"key": k, "issue": "unexpected plan"})
        elif k in actual and not all(equivalent(existing[k][f], actual[k][f]) for f in
                                    ("timestamp_utc", "price", "trade_plan", "direction", "pair")):
            errors.append({"key": k, "issue": "ledger plan differs from replay"})
        if epoch(plan["timestamp_utc"]) < oldest and k in prior:
            res = prior[k]
        else:
            res = book[plan["pair"]].outcome(plan, asof)
            if k in prior and not equivalent(res, prior[k]):
                errors.append({"key": k, "issue": "settlement mismatch"})
        trades.append(dict(res, key=k, pair=plan["pair"], timestamp_utc=plan["timestamp_utc"],
                           direction=plan["direction"]))
    replay = account(trades, events[0]["payload"], events[0]["timestamp_utc"])
    compare = ("plans", "counts", "closed", "wins", "balance_eur", "costs_eur",
               "profit_factor", "win_rate_pct", "max_drawdown_pct")
    account_diff = [field for field in compare if not equivalent(replay[field], saved["paper"][field])]
    if account_diff:
        errors.append({"account": account_diff})
    observed = defaultdict(set)
    for row in history:
        observed[row["signal_candle_utc"]].add(row["pair"])
    return {"observations": len(history), "pairs": sorted({r["pair"] for r in history}),
            "pairs_by_candle": {t: sorted(pairs) for t, pairs in sorted(observed.items())},
            "candles_by_pair_count": dict(Counter(len(pairs) for pairs in observed.values())),
            "from": history[0]["timestamp_utc"], "as_of": asof.isoformat(), "fields": fields,
            "observed_plans": len(expected), "recomputed_plans": len(actual),
            "paper": replay, "mismatches": len(errors), "examples": errors[:10],
            "passed": not errors and set(actual) == expected}


def run(root, out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((root / "manifest.json").read_text())
    events = read_events(root / "events.jsonl")
    comparison = compare_live(root, events)
    print("LIVE CHECK", json.dumps({k: v for k, v in comparison.items()
                                    if k not in {"paper", "pairs_by_candle"}}), flush=True)
    report = {"generated_at": datetime.now(timezone.utc).isoformat(),
              "commit": os.getenv("GITHUB_SHA"), "workflow_run": os.getenv("GITHUB_RUN_ID"),
              "lookback_closed_bars": LOOKBACK, "modeled_delay_seconds": 1,
              "tracker_run": int((root / "tracker-run.txt").read_text()),
              "interval_min": STEP // 60, "exchange": "Kraken", "mode": "paper_replay",
              "basket": "fixed_from_recorded_scans", "inputs": manifest,
              "config": events[0]["payload"], "comparison": comparison}
    (out / "comparison.json").write_text(json.dumps(comparison, indent=2, allow_nan=False))
    if not comparison["passed"]:
        raise ValueError("Replay does not match the recorded decision path")
    if manifest["unavailable"] or set(manifest["quarter_sha256"]) != set(QUARTERS):
        raise ValueError("Incomplete Kraken quarterly archives")
    raw = json.loads((root / "quarters.json").read_text())
    if sorted(raw) != manifest["pairs"]:
        raise ValueError("Incomplete basket")
    report["historical"], records = archive_replay(raw, events[0]["payload"])
    for name in ("full", "last_61_days"):
        values = report["historical"][name]
        print(name, {k: v for k, v in values.items() if k not in {"recent", "attribution"}})
    (out / "trades.jsonl").write_text("".join(json.dumps(t, allow_nan=False) + "\n" for t in records))
    (out / "kraken_backtest_results.json").write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=Path("replay-output"))
    args = parser.parse_args()
    run(args.inputs, args.output)
