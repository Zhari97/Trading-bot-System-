"""Build outcome measurements from recent live-signal journal artifacts.

Instrumentation/research only: this module does not change signal generation,
alert gating, execution, thresholds, or trade-plan construction.
"""

from __future__ import annotations

import io
import json
import os
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from paper_trading import closed_window, reconcile, resolve_plan

REPO = os.environ.get("GITHUB_REPOSITORY", "").strip()
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
INTERVAL_MIN = int(os.environ.get("INTERVAL_MIN", "15"))
HORIZONS_H = (1, 4, 12, 24)
PAPER_BRANCH = os.environ.get("PAPER_BRANCH")
OUT_DIR = Path("data/outcomes")
OUT_JSONL = OUT_DIR / "signal_outcomes.jsonl"
OUT_SUMMARY = OUT_DIR / "summary.json"

SESSION = requests.Session()
SESSION.headers.update({"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"})


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _github_get(url: str, **params):
    r = SESSION.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def journal_artifacts(since):
    # Other workflows share the listing. Never confuse 100 artifacts with 100 scans.
    page = 1
    seen = set()
    while True:
        batch = _github_get(
            f"https://api.github.com/repos/{REPO}/actions/artifacts", per_page=100, page=page,
        ).get("artifacts", [])
        for item in batch:
            if _parse_ts(item["created_at"]) < since:
                return
            run = item.get("workflow_run") or {}
            if (not item["name"].startswith("live-signal-journal-") or item["expired"]
                    or run.get("head_branch") != "main" or not run.get("repository_id")
                    or run.get("head_repository_id") != run["repository_id"] or item["id"] in seen):
                continue
            seen.add(item["id"])
            yield item
        if len(batch) < 100:
            return
        page += 1


def collect_signal_records(since) -> list[dict]:
    if not REPO or not TOKEN:
        raise RuntimeError("GITHUB_REPOSITORY/GITHUB_TOKEN required")

    records = {}
    for artifact in journal_artifacts(since):
        archive = SESSION.get(artifact["archive_download_url"], timeout=30)
        archive.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(archive.content)) as zf:
            members = [n for n in zf.namelist() if n.endswith("signal_history.jsonl")]
            if not members:
                continue
            for line in zf.read(members[0]).decode("utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                key = (str(row.get("pair", "")).upper(), str(row.get("timestamp_utc", "")))
                if key[0] and key[1]:
                    records[key] = row
    return sorted(records.values(), key=lambda r: r.get("timestamp_utc", ""))


def fetch_ohlc(pair: str, interval_min: int) -> list[dict]:
    r = requests.get(
        "https://api.kraken.com/0/public/OHLC",
        params={"pair": pair, "interval": interval_min},
        timeout=20,
    )
    r.raise_for_status()
    payload = r.json()
    if payload.get("error"):
        raise RuntimeError(f"Kraken error for {pair}: {payload['error']}")
    result = payload["result"]
    key = next(k for k in result if k != "last")
    return [
        {
            "ts": int(c[0]),
            "open": float(c[1]),
            "high": float(c[2]),
            "low": float(c[3]),
            "close": float(c[4]),
        }
        for c in result[key]
    ]


def directional_return(direction: str, entry: float, close: float) -> float | None:
    if not entry or not close or direction not in ("LONG", "SHORT"):
        return None
    raw = (close - entry) / entry
    return raw if direction == "LONG" else -raw


def evaluate_signal(signal: dict, candles: list[dict], now: datetime) -> dict:
    ts = _parse_ts(signal["timestamp_utc"])
    entry = float(signal.get("price", 0) or 0)
    direction = str(signal.get("direction", "NEUTRO")).upper()
    interval = timedelta(minutes=INTERVAL_MIN)
    step = INTERVAL_MIN * 60
    start, future, gap = closed_window(signal["timestamp_utc"], candles, now, step)
    result = dict(signal)
    result["evaluated_at_utc"] = now.isoformat()
    result["outcomes"] = {}

    for hours in HORIZONS_H:
        target = ts + timedelta(hours=hours)
        horizon_candle = next(
            (
                c for c in future
                if datetime.fromtimestamp(c["ts"], tz=timezone.utc) + interval >= target
            ),
            None,
        )
        key = f"{hours}h"
        if horizon_candle is None:
            # A late final bar is still pending. Mark holes once later data is available.
            missing = gap and any(start + hours * 3600 <= c["ts"] + step <= now.timestamp()
                                  for c in candles)
            result["outcomes"][key] = {"status": "INCOMPLETE" if missing else "PENDING"}
            continue

        window = [c for c in future if c["ts"] <= horizon_candle["ts"]]
        close = horizon_candle["close"]
        returns = directional_return(direction, entry, close)
        favorable = None
        adverse = None
        if direction == "LONG":
            favorable = max((c["high"] - entry) / entry for c in window) if entry else None
            adverse = min((c["low"] - entry) / entry for c in window) if entry else None
        elif direction == "SHORT":
            favorable = max((entry - c["low"]) / entry for c in window) if entry else None
            adverse = min((entry - c["high"]) / entry for c in window) if entry else None

        candle_close_ts = datetime.fromtimestamp(horizon_candle["ts"], tz=timezone.utc) + interval
        result["outcomes"][key] = {
            "status": "READY" if candle_close_ts >= target else "PENDING",
            "close": close,
            "directional_return_pct": returns * 100 if returns is not None else None,
            "mfe_pct": favorable * 100 if favorable is not None else None,
            "mae_pct": adverse * 100 if adverse is not None else None,
            "observed_until_utc": candle_close_ts.isoformat(),
        }

    plan = signal.get("trade_plan") or {}
    if plan and direction in ("LONG", "SHORT"):
        result["trade_plan_outcome"] = resolve_plan(signal, start, future, gap, step)
    return result


def _score_bucket(value) -> str:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return "UNKNOWN"
    if score < 20:
        return "0-19"
    if score < 40:
        return "20-39"
    if score < 60:
        return "40-59"
    if score < 80:
        return "60-79"
    return "80-100"


def _group_stats(rows: list[dict], field: str) -> dict:
    groups = {}
    for row in rows:
        value = str(row.get(field, "UNKNOWN"))
        groups.setdefault(
            value,
            {
                "signals": 0,
                "ready_1h": 0,
                "positive_1h": 0,
                "_returns": [],
                "_mfe": [],
                "_mae": [],
            },
        )
        groups[value]["signals"] += 1
        outcome = row.get("outcomes", {}).get("1h", {})
        if outcome.get("status") == "READY" and outcome.get("directional_return_pct") is not None:
            ret = float(outcome["directional_return_pct"])
            groups[value]["ready_1h"] += 1
            groups[value]["positive_1h"] += int(ret > 0)
            groups[value]["_returns"].append(ret)
            if outcome.get("mfe_pct") is not None:
                groups[value]["_mfe"].append(float(outcome["mfe_pct"]))
            if outcome.get("mae_pct") is not None:
                groups[value]["_mae"].append(float(outcome["mae_pct"]))

    for stats in groups.values():
        values = stats.pop("_returns")
        mfe = stats.pop("_mfe")
        mae = stats.pop("_mae")
        stats["mean_return_1h_pct"] = sum(values) / len(values) if values else None
        stats["mean_mfe_1h_pct"] = sum(mfe) / len(mfe) if mfe else None
        stats["mean_mae_1h_pct"] = sum(mae) / len(mae) if mae else None
        stats["positive_rate_1h_pct"] = (
            100 * stats["positive_1h"] / stats["ready_1h"] if stats["ready_1h"] else None
        )
    return groups


def build_summary(rows: list[dict]) -> dict:
    ready = [r for r in rows if r.get("outcomes")]
    summary = {
        "signals": len(rows),
        "outcome_errors": sum(1 for r in rows if r.get("outcomes", {}).get("error")),
        "latest_signal_timestamp_utc": max(
            (str(r.get("timestamp_utc")) for r in rows if r.get("timestamp_utc")),
            default=None,
        ),
        "ready_by_horizon": {},
    }
    for h in HORIZONS_H:
        horizon_key = f"{h}h"
        horizon_outcomes = [
            r.get("outcomes", {}).get(horizon_key, {})
            for r in ready
            if r.get("outcomes", {}).get(horizon_key)
        ]
        values = [
            o.get("directional_return_pct")
            for o in horizon_outcomes
            if o.get("status") == "READY" and o.get("directional_return_pct") is not None
        ]
        horizon_rows = [
            o for o in horizon_outcomes
            if o.get("status") == "READY"
        ]
        pending_count = sum(o.get("status") == "PENDING" for o in horizon_outcomes)
        mfe_values = [
            float(o["mfe_pct"]) for o in horizon_rows if o.get("mfe_pct") is not None
        ]
        mae_values = [
            float(o["mae_pct"]) for o in horizon_rows if o.get("mae_pct") is not None
        ]
        summary["ready_by_horizon"][f"{h}h"] = {
            "count": len(values),
            "pending_count": pending_count,
            "incomplete_count": sum(o.get("status") == "INCOMPLETE" for o in horizon_outcomes),
            "coverage_pct": 100 * len(values) / len(rows) if rows else None,
            "mean_return_pct": sum(values) / len(values) if values else None,
            "positive_count": sum(v > 0 for v in values),
            "negative_count": sum(v < 0 for v in values),
            "mean_mfe_pct": sum(mfe_values) / len(mfe_values) if mfe_values else None,
            "mean_mae_pct": sum(mae_values) / len(mae_values) if mae_values else None,
        }

    summary["by_direction"] = _group_stats(rows, "direction")
    summary["by_level"] = _group_stats(rows, "level")
    summary["by_pair"] = _group_stats(rows, "pair")

    score_rows = []
    for row in rows:
        item = dict(row)
        item["score_bucket"] = _score_bucket(row.get("score"))
        score_rows.append(item)
    summary["by_score_bucket"] = _group_stats(score_rows, "score_bucket")
    return summary


def archive_file(name):
    response = SESSION.get(
        f"https://api.github.com/repos/{REPO}/contents/{name}",
        params={"ref": PAPER_BRANCH}, headers={"Accept": "application/vnd.github.raw+json"},
        timeout=30,
    )
    response.raise_for_status()
    return response.content


def main() -> None:
    now = datetime.now(timezone.utc)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    since = now - timedelta(hours=36)
    ledger = OUT_DIR / "events.jsonl"
    if PAPER_BRANCH:
        if INTERVAL_MIN != 15:
            raise ValueError("Paper tracking requires 15m candles")
        ledger.write_bytes(archive_file("events.jsonl"))
        previous = json.loads(archive_file("summary.json"))
        last = _parse_ts(previous["evaluated_at_utc"])
        since = min(since, last - timedelta(hours=1))
        if now - last > timedelta(days=7):
            print("::warning::Paper archive needs review: over 7 days without updates")
            since = now - timedelta(days=7)
    records = collect_signal_records(since)
    cache = {}

    def prices(pair):
        if pair not in cache:
            try:
                cache[pair] = fetch_ohlc(pair, INTERVAL_MIN)
            except (requests.RequestException, ValueError, RuntimeError, KeyError, StopIteration, IndexError):
                print(f"::warning::Market data unavailable for {pair}")
                cache[pair] = []
            time.sleep(1)
        return cache[pair]

    rows = []
    for signal in records:
        pair = str(signal.get("pair", "")).upper()
        if not pair:
            continue
        try:
            candles = prices(pair)
            if not candles:
                raise ValueError("Market data unavailable")
            rows.append(evaluate_signal(signal, candles, now))
        except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
            rows.append(dict(signal, outcomes={"error": str(exc)}))

    summary = build_summary(rows)
    summary["evaluated_at_utc"] = now.isoformat()
    if PAPER_BRANCH:
        paper = reconcile(ledger, records, prices, now)
        summary["paper"] = paper
        print(f"Paper simulation: {paper['closed']}/{paper['target']} closed, {paper['plans']} plans")
    with OUT_JSONL.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Outcome tracker: {len(rows)} unique signals; since {since.isoformat()}")


if __name__ == "__main__":
    main()
