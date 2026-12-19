"""Append-only paired V1/V2 experiment, independent of the existing paper ledger."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from audit_ledger import append_event, verify
from kraken_backtest import Timeline, equivalent
from paper_trading import DAY, DEFAULTS, STEP, closed_window, epoch, iso, read_events, reconcile
from shadow_v2.engine import VERSION, WINDOW, Unavailable, decide

ARMS = ("v1", "v2")
PAIR = re.compile(r"[A-Z0-9]{2,14}USD")
PINNED = ("shadow_v2/engine.py", "shadow_v2/forward.py", "shadow_v2/collector.py",
          "signal_engine.py", "signal_engine_replay_adapter.py", "signal_timing_guard.py",
          "signal_quality_guard.py", "run_signal_guard.py", "trade_plan.py", "paper_trading.py",
          "cost_model.py", "kraken_backtest.py", "kraken_data.py", "signal_history.py",
          "segnale_crypto_binance.py", "audit_ledger.py")
MATCH_FIELDS = ("price", "level", "direction", "paper_eligible", "trade_plan", "score", "confluence")


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def rules():
    base = Path(__file__).resolve().parents[1]
    return {f: hashlib.sha256((base/f).read_bytes()).hexdigest() for f in PINNED}


def initialize(root):
    root.mkdir(exist_ok=True, parents=True)
    if any(root.iterdir()):
        raise ValueError("Refusing to overwrite an existing comparison")
    event = append_event("PAPER_START", DEFAULTS, path=root/"v1.jsonl")
    (root/"v2.jsonl").write_bytes((root/"v1.jsonl").read_bytes())
    genesis = {"version": VERSION, "started": event["timestamp_utc"], "rules": rules(),
               "start_hash": event["record_hash"], "config": DEFAULTS}
    write(root/"experiment.json", genesis)
    start = append_event("DIRECTION_START", genesis, path=root/"directions.jsonl")
    seed = {"started": genesis["started"], "version": VERSION, "batches": 0, "matched": 0,
            "attempts": 0, "missed_intervals": 0, "last_candle": None, "latest": [],
            "last_run": None, "reasons": {}, "excluded": {}, "history": None,
            "heads": {"v1": event["record_hash"], "v2": event["record_hash"],
                      "directions": start["record_hash"]}}
    write(root/"summary.json", seed)


def checked(path):
    events = [json.loads(line) for line in path.read_text().splitlines()]
    result = verify(path)
    if not events or not result["valid"] or len(events) != result["events"]:
        raise ValueError("Invalid history " + path.name)
    return events


def restore(root):
    cfg = json.loads((root/"experiment.json").read_text())
    state = json.loads((root/"summary.json").read_text())
    if (cfg["rules"] != rules() or cfg["config"] != DEFAULTS or cfg["version"] != VERSION
            or cfg["started"] != state["started"]):
        raise ValueError("Comparison parameters changed. Keep existing accounts isolated.")
    ledgers = {arm: read_events(root/(arm+".jsonl")) for arm in ARMS}
    directions = checked(root/"directions.jsonl")
    if directions[0]["payload"] != cfg or directions[-1]["record_hash"] != state["heads"]["directions"]:
        raise ValueError("Direction ledger diverged")
    for arm, events in ledgers.items():
        if (events[0]["record_hash"] != cfg["start_hash"] or
                events[-1]["record_hash"] != state["heads"][arm]):
            raise ValueError("Paper ledger diverged")
    if state["history"]:
        day = state["history"]["day"]
        datetime.strptime(day, "%Y-%m-%d")
        last = checked(root/"scans"/(day+".jsonl"))[-1]
        if (last["record_hash"] != state["history"]["hash"]
                or last["payload"]["source_run"] != state["last_run"]):
            raise ValueError("Scan ledger diverged")
    return state, ledgers, directions


def plans_and_closed(events):
    plans = {e["payload"]["key"]: e["payload"] for e in events if e["event_type"] == "PLAN"}
    closed = {e["payload"]["key"] for e in events if e["event_type"] == "RESULT"}
    return plans, closed


def required_markets(ledgers, directions):
    scored = {(e["payload"]["arm"], e["payload"]["key"]) for e in directions[1:]}
    needed = set()
    for arm, events in ledgers.items():
        plans, closed = plans_and_closed(events)
        for k, plan in plans.items():
            if k not in closed or (arm, k) not in scored:
                needed.add(plan["pair"])
    return needed


def paired(row, bars, book, now):
    t = epoch(row["signal_candle_utc"])
    sent = epoch(row["timestamp_utc"])
    if not t+STEP <= sent <= book["received"] <= now < t+2*STEP:
        raise Unavailable("OUTSIDE_WINDOW")
    if not bars or bars[-1]["ts"] != t:
        raise Unavailable("STALE_PRICE")
    candidate = decide(row["pair"], bars, int(t), now, book)
    size = row.get("closed_bar_count")
    if not isinstance(size, int) or not WINDOW <= size <= len(bars):
        raise Unavailable("DIFFERENT_WINDOW")
    market = Timeline(bars)
    if market.contiguous[-1] < size:
        raise Unavailable("MISSING_BAR")
    rebuilt = market.signal(row["pair"], len(bars)-1, row["timestamp_utc"],
                            row.get("previous_alert"), size)
    if any(not equivalent(rebuilt[k], row[k]) for k in MATCH_FIELDS):
        raise Unavailable("V1_MISMATCH")
    reference = {key: row[key] for key in MATCH_FIELDS}
    reference.update(timestamp_utc=candidate["timestamp_utc"], signal_candle_utc=iso(t), pair=row["pair"])
    return reference, candidate


def score_directions(root, prices, now):
    path = root/"directions.jsonl"
    past = checked(path)
    scored = {(e["payload"]["arm"], e["payload"]["key"]): e["payload"] for e in past[1:]}
    if len(scored) != len(past)-1:
        raise ValueError("Duplicate direction observation")
    summary = {}
    for arm in ARMS:
        plans, _ = plans_and_closed(read_events(root/(arm+".jsonl")))
        counts = Counter()
        for key, plan in plans.items():
            old = scored.get((arm, key))
            if old:
                counts[old["result"]] += 1
                continue
            start, bars, gap = closed_window(plan["timestamp_utc"], prices.get(plan["pair"], []), now)
            if len(bars) >= 16:
                first, last = bars[0]["open"], bars[15]["close"]
                delta = (last-first) * (1 if plan["direction"] == "LONG" else -1)
                result = "HIT" if delta > 0 else "MISS" if delta < 0 else "FLAT"
                info = {"open": first, "close": last, "at": iso(start+16*STEP)}
            elif gap and now.timestamp() > start+8*DAY:
                result, info = "GAP", {}
            else:
                counts["MISSING" if gap else "PENDING"] += 1
                continue
            append_event("FOUR_HOURS", dict(info, arm=arm, key=key, result=result), path=path)
            counts[result] += 1
        n = counts["HIT"] + counts["MISS"]
        summary[arm] = {"counts": dict(counts), "evaluated": n,
                        "accuracy_pct": 100*counts["HIT"]/n if n else None}
    return summary


def reading(account):
    numbers = ("initial_eur", "balance_eur", "net_eur", "costs_eur", "cost_pct", "plans",
               "closed", "wins", "win_rate_pct", "profit_factor", "max_drawdown_pct", "counts")
    return {k: account[k] for k in numbers}


def update(root, source, source_commit, build, rows, prices, snapshots, now):
    """No network. Only results produced in a private working copy can be published."""
    state, _, _ = restore(root)
    if not rows or len(rows) > 40 or len({r["pair"] for r in rows}) != len(rows):
        raise ValueError("Missing or repeated source pairs")
    if source == state["last_run"]:
        return state
    last = epoch(state["last_candle"]) if state["last_candle"] else None
    entries = {arm: [] for arm in ARMS}
    reasons, excluded = Counter(state["reasons"]), Counter(state["excluded"])
    decisions, latest, fresh = [], [], []
    for row in sorted(rows, key=lambda x: x["pair"]):
        p = row["pair"]
        if not PAIR.fullmatch(p):
            raise ValueError("Invalid market")
        t = epoch(row["signal_candle_utc"])
        item = {"pair": p, "candle": iso(t), "observed_v1": row["timestamp_utc"]}
        try:
            if last is not None and t <= last:
                raise Unavailable("REPEATED_OR_OLD")
            if t % STEP or t+STEP > now.timestamp():
                raise Unavailable("INVALID_TIME")
            fresh.append(t)
            snap = snapshots.get(p, {})
            if "error" in snap or not snap or p not in prices:
                raise Unavailable(snap.get("error", "NO_DATA"))
            if not epoch(state["started"]) <= snap["now"] <= now.timestamp():
                raise Unavailable("OUTSIDE_EXPERIMENT")
            # Processing the last pair must not make an earlier one backdated.
            if now.timestamp() + 5 >= t+2*STEP:
                raise Unavailable("OUTSIDE_WINDOW")
            v1, v2 = paired(row, prices[p], snap["book"], snap["now"])
            for arm, signal in [("v1", v1), ("v2", v2)]:
                entries[arm].append(signal)
            item.update(v1=v1, v2=v2)
            reasons[v2["reason"]] += 1
            latest.append({"pair": p, "regime": v2["features"]["regime"], "reason": v2["reason"],
                           "v1": v1["direction"] if v1["paper_eligible"] else "—",
                           "v2": v2["direction"] if v2["paper_eligible"] else "—",
                           "spread_bps": round(v2["quote"]["spread_bps"], 3),
                           "volume_ratio": round(v2["features"]["rel_volume"], 2)})
        except Unavailable as e:
            item["excluded"] = str(e)
            excluded[str(e)] += 1
            latest.append({"pair": p, "excluded": str(e)})
        decisions.append(item)
    if not fresh:
        return state
    cutoff = max(fresh)
    if last is not None:
        state["missed_intervals"] += max(0, int((cutoff-last) // STEP) - 1)
    accounts = {}
    for arm in ARMS:
        path = root/(arm+".jsonl")
        stats = reconcile(path, entries[arm], lambda p: prices.get(p, []), now)
        if stats["counts"].get("INVALID"):
            raise ValueError("Invalid plan")
        accounts[arm] = reading(stats)
        accounts[arm]["return_pct"] = 100 * stats["net_eur"] / stats["initial_eur"]
        state["heads"][arm] = read_events(path)[-1]["record_hash"]
    scores = score_directions(root, prices, now)
    state["heads"]["directions"] = checked(root/"directions.jsonl")[-1]["record_hash"]
    day = iso(cutoff)[:10]
    log = root/"scans"/(day+".jsonl")
    payload = {"source_run": source, "source_commit": source_commit, "build": build,
               "as_of": now.isoformat(), "previous": state["history"], "pairs": decisions,
               "heads": state["heads"]}
    ev = append_event("PAIRED_SCAN", payload, path=log)
    elapsed = (now.timestamp()-epoch(state["started"]))/DAY
    ready = elapsed >= 30 and min(s["closed"] for s in accounts.values()) >= DEFAULTS["target"]
    state.update(batches=state["batches"]+1, attempts=state["attempts"]+len(rows),
                 matched=state["matched"]+len(entries["v2"]), as_of=now.isoformat(),
                 last_candle=iso(cutoff), last_run=source, source_commit=source_commit, build=build,
                 history={"day": day, "hash": ev["record_hash"]}, reasons=dict(reasons),
                 excluded=dict(excluded), latest=latest, accounts=accounts, four_hours=scores,
                 difference_pp=accounts["v2"]["return_pct"]-accounts["v1"]["return_pct"],
                 status="REVIEW" if ready else "COLLECTING", real_orders=False)
    write(root/"summary.json", state)
    restore(root)
    return state
