"""Persistenza minimale e sicura dello stato osservabile della dashboard."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

MAX_HISTORY = 200
STATE_FILE = Path(os.environ.get("DASHBOARD_STATE_FILE", "data/dashboard_state.json"))


def _empty_state():
    return {"updated_at": None, "status": {"state": "WAITING", "timeframe_minutes": int(os.environ.get("INTERVAL_MIN", "15"))}, "markets": {}, "history": [], "telegram": {"configured": False}}


def read_state():
    try:
        with STATE_FILE.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else _empty_state()
    except (OSError, json.JSONDecodeError):
        return _empty_state()


def _write_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = STATE_FILE.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, separators=(",", ":"))
    temporary.replace(STATE_FILE)


def save_analysis(analysis, guard_status="PASS", guard_reason="", telegram_status="NOT_SENT"):
    """Registra esclusivamente dati già calcolati dal motore, mai segreti."""
    classification = analysis["classificazione"]
    ctx = analysis["ctx"]
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "timestamp": now,
        "pair": analysis["pair"],
        "price": round(float(analysis["prezzo"]), 8),
        "rsi": round(float(ctx.rsi14[ctx.i]), 2),
        "score": analysis["score"],
        "confluence": analysis["confluenza"],
        "direction": classification.get("direzione", "NEUTRO"),
        "classification": classification.get("livello", "WATCH"),
        "reason": classification.get("motivo", ""),
        "counter_trend": bool(classification.get("controtrend")),
        "guard_rail": {"status": guard_status, "reason": guard_reason},
        "telegram": telegram_status,
        "categories": analysis["categorie"],
        "weights": {"long": analysis["peso_long"], "short": analysis["peso_short"]},
        "strategies": [
            {key: result[key] for key in ("nome", "voto", "motivo", "attivo")}
            for result in analysis["risultati"]
        ],
    }
    state = read_state()
    _append_record(state, record)
    _write_state(state)
    return record


def _append_record(state, record):
    """Aggiorna lo stato usando un record già validato e senza segreti."""
    timestamp = record["timestamp"]
    state["updated_at"] = timestamp
    state["status"] = {"state": "ACTIVE", "timeframe_minutes": int(os.environ.get("INTERVAL_MIN", "15")), "updated_at": timestamp}
    state.setdefault("markets", {})[record["pair"]] = record
    state["history"] = (state.get("history", []) + [record])[-MAX_HISTORY:]
    telegram = state.setdefault("telegram", {"configured": False})
    telegram["configured"] = bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))
    if record.get("telegram") == "SENT":
        telegram["last_alert"] = record


def restore_history(records):
    state = read_state()
    merged = {(r["timestamp"], r["pair"]): r for r in records + state["history"]}
    state["history"] = []
    for key in sorted(merged)[-MAX_HISTORY:]:
        _append_record(state, merged[key])
    _write_state(state)


def save_ingested_record(record):
    """Persist un record V2.2 già prodotto dal runner remoto.

    L'endpoint Flask valida e normalizza il payload prima di chiamare questa
    funzione; qui non vengono mai salvati token o altri segreti.
    """
    state = read_state()
    _append_record(state, record)
    _write_state(state)
    return record
