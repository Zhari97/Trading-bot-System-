"""Forward-only simulated fills. No exchange client, credentials or order methods."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from audit_ledger import append_event, verify
from cost_model import CostModel, net_pnl_pct

# Percent points on entry notional. These are scenario assumptions, not account fees.
DEFAULTS = {
    "version": 1, "initial_eur": 1000.0, "allocation_pct": 5.0, "target": 100,
    "costs": asdict(CostModel(entry_fee_pct=0.40, exit_fee_pct=0.40,
                              spread_pct=0.05, slippage_pct=0.05)),
}
STEP = 900
DAY = 86400
CLOSED = {"TP", "SL", "TIMEOUT"}


def epoch(value: str) -> float:
    ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if ts.tzinfo is None:
        raise ValueError("Missing timezone")
    return ts.timestamp()


def iso(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def closed_window(timestamp, candles, now, step=STEP):
    """Only take the contiguous prefix after emission. Never skip over a hole."""
    start = math.ceil(epoch(timestamp) / step) * step
    end = min(start + DAY, int(now.timestamp()) // step * step)
    bars = []
    for c in sorted(candles, key=lambda x: x["ts"]):
        if c["ts"] < start:
            continue
        if c["ts"] >= end:
            break
        if c["ts"] != start + len(bars) * step:
            return start, bars, True
        prices = [c[k] for k in ("low", "high", "close")] + [c.get("open", c["close"])]
        if not (all(math.isfinite(p) and p > 0 for p in prices)
                and min(prices) == c["low"] and max(prices) == c["high"]):
            return start, bars, True
        bars.append(c)
    return start, bars, start + len(bars) * step < end


def resolve_plan(signal, start, bars, gap, step=STEP):
    """Fill at next complete bar's open only if in zone, exit on first touch."""
    p = signal["trade_plan"]
    side = signal["direction"]
    tp, sl = float(p["take_profit"]), float(p["stop_loss"])
    ref = float(p.get("entry", signal["price"]))
    lo, hi = float(p["entry_zone_low"]), float(p["entry_zone_high"])
    long = side == "LONG"
    valid = (side in ("LONG", "SHORT") and p.get("direction", side) == side
             and all(math.isfinite(x) and x > 0 for x in (tp, sl, ref, lo, hi))
             and lo <= ref <= hi and (sl < lo and hi < tp if long else tp < lo and hi < sl))
    if not valid:
        raise ValueError("Invalid trade plan")
    result = {"entry_at": iso(start), "tp_hit": False, "sl_hit": False}
    if not bars:
        return dict(result, status="DATA_GAP" if gap else "PENDING")
    entry = bars[0]["open"]
    if not lo <= entry <= hi:
        return dict(result, status="NO_FILL", observed_open=entry)
    result["entry"] = entry
    for bar in bars:
        opened, high, low = bar["open"], bar["high"], bar["low"]
        at = bar["ts"] + step
        sl_hit = low <= sl if long else high >= sl
        tp_hit = high >= tp if long else low <= tp
        # The opening print is ordered before the other two extrema.
        if (opened <= sl if long else opened >= sl):
            status, price = "SL", opened
        elif (opened >= tp if long else opened <= tp):
            status, price = "TP", tp
        elif sl_hit and tp_hit:
            return dict(result, status="AMBIGUOUS", exit_at=iso(at), tp_hit=True, sl_hit=True)
        elif sl_hit:
            status, price = "SL", sl
        elif tp_hit:
            status, price = "TP", tp
        elif at == start + DAY:
            status, price = "TIMEOUT", bar["close"]
        else:
            continue
        return dict(result, status=status, exit_at=iso(at), exit=price,
                    tp_hit=status == "TP", sl_hit=status == "SL",
                    gross_pct=(1 if long else -1) * 100 * (price - entry) / entry)
    return dict(result, status="DATA_GAP" if gap else "OPEN")


def read_events(path: Path):
    # The general ledger reader tolerates broken JSON lines. Never do so for balances.
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    check = verify(path)
    if (not events or not check["valid"] or check["events"] != len(events)
            or events[0]["event_type"] != "PAPER_START" or events[0]["payload"]["version"] != 1):
        raise ValueError("Invalid paper history")
    return events


def reconcile(path, signals, prices, now):
    """Append eligible plans once per candle. Retry unresolved plans across runs."""
    events = read_events(path)
    start = epoch(events[0]["timestamp_utc"])
    plans, settled = {}, {}
    for event in events[1:]:
        data = event["payload"]
        key = data["key"]
        if event["event_type"] == "PLAN" and key not in plans:
            plans[key] = data
        elif event["event_type"] == "RESULT" and key in plans and key not in settled:
            settled[key] = data["result"]
        else:
            raise ValueError("Unexpected paper history event")
    for s in sorted(signals, key=lambda r: r["timestamp_utc"]):
        if (s.get("paper_eligible") is not True or s.get("level") != "FORTE"
                or not s.get("trade_plan") or epoch(s["timestamp_utc"]) < start):
            continue
        key = s["pair"] + "/" + s["signal_candle_utc"]
        if key in plans:
            continue
        plan = {field: s[field] for field in ("pair", "timestamp_utc", "price", "direction", "trade_plan")}
        plan["key"] = key
        append_event("PLAN", plan, path=path)
        plans[key] = plan
    for key, plan in plans.items():
        if key in settled:
            continue
        pair = plan["pair"]
        try:
            window = closed_window(plan["timestamp_utc"], prices(pair), now)
            outcome = resolve_plan(plan, *window)
        except (KeyError, ValueError, TypeError, ArithmeticError):
            outcome = {"status": "INVALID"}
        state = outcome["status"]
        if state not in {"OPEN", "PENDING", "DATA_GAP"} or (
                state == "DATA_GAP" and now.timestamp() - epoch(plan["timestamp_utc"]) > 8 * DAY):
            append_event("RESULT", {"key": key, "result": outcome}, path=path)
        settled[key] = outcome
    read_events(path)
    trades = [dict(pair=p["pair"], direction=p["direction"], key=k,
                   timestamp_utc=p["timestamp_utc"], **settled[k]) for k, p in plans.items()]
    return account(trades, events[0]["payload"], events[0]["timestamp_utc"])


def account(trades, config, started_at, *, include_records=False):
    """Replay chronologically. Close simultaneous trades as a batch before new fills."""
    initial = config["initial_eur"]
    costs = CostModel(**config["costs"])
    balance = peak = initial
    drawdown = fees = 0.0
    positions, closes = {}, defaultdict(list)
    realized = []
    ordered = sorted((t.copy() for t in trades), key=lambda t: (t["timestamp_utc"], t["pair"]))
    entries = defaultdict(list)
    for t in ordered:
        if t["status"] in CLOSED | {"OPEN", "AMBIGUOUS"} or (t["status"] == "DATA_GAP" and "entry" in t):
            entries[t["entry_at"]].append(t)
            if t.get("exit_at"):
                closes[t["exit_at"]].append(t)
            elif t["status"] == "DATA_GAP":
                closes[iso(int(epoch(t["entry_at"])) + DAY)].append(t)
    for at in sorted(set(entries) | set(closes)):
        for t in closes[at]:
            if positions.get(t["pair"]) is not t:
                continue
            del positions[t["pair"]]
            if t["status"] in CLOSED:
                t["net_pct"] = net_pnl_pct(t["gross_pct"], costs)
                pnl = t["notional_eur"] * t["net_pct"] / 100
                t["pnl_eur"] = round(pnl, 6)
                realized.append(pnl)
                fees += t["notional_eur"] * costs.round_trip_cost_pct() / 100
                balance += pnl
        peak = max(peak, balance)
        drawdown = max(drawdown, 100 * (peak - balance) / peak)
        for t in entries[at]:
            free = balance - sum(p["notional_eur"] for p in positions.values())
            size = min(balance * config["allocation_pct"] / 100, free)
            if t["pair"] in positions or size < 0.01:
                t["status"] = "SKIPPED"
                continue
            t["notional_eur"] = size
            positions[t["pair"]] = t
    n = len(realized)
    wins = sum(r > 0 for r in realized)
    losses = -sum(r for r in realized if r < 0)
    gains = sum(r for r in realized if r > 0)
    return {
        "started_at": started_at, "initial_eur": initial, "balance_eur": round(balance, 6),
        "net_eur": round(balance - initial, 6), "costs_eur": round(fees, 6),
        "cost_pct": costs.round_trip_cost_pct(), "allocation_pct": config["allocation_pct"],
        "plans": len(trades), "closed": n, "target": config["target"], "wins": wins,
        "win_rate_pct": 100 * wins / n if n else None,
        "profit_factor": gains / losses if losses else None,
        "max_drawdown_pct": drawdown if n else None,
        "counts": dict(Counter(t["status"] for t in ordered)),
        "recent": ordered[-10:][::-1],
        **({"records": ordered} if include_records else {}),
    }
