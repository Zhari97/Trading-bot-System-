"""Entry point GitHub Actions with timing and deduplication guards."""
from __future__ import annotations

import datetime as dt
import os
import json
from pathlib import Path
import requests

snapshot = Path("data/dashboard.json")
pending = []

from signal_timing_guard import candle_is_closed, should_emit_signal
import signal_engine
from signal_quality_guard import analizza_coppia_con_guard

signal_engine.analizza_coppia = analizza_coppia_con_guard

import segnale_crypto_binance
from trade_plan import costruisci_trade_plan, format_trade_plan

_base_report = segnale_crypto_binance.costruisci_report
segnale_crypto_binance.costruisci_report = lambda pair, analysis: _base_report(pair, analysis) + format_trade_plan(costruisci_trade_plan(analysis))


def _expected_closed_candle_open(now: dt.datetime, interval_minutes: int) -> dt.datetime:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    interval_seconds = interval_minutes * 60
    bucket = int(now.timestamp()) // interval_seconds
    return dt.datetime.fromtimestamp((bucket - 1) * interval_seconds, tz=dt.timezone.utc)


def _ingest_dashboard(
    record: dict | None,
    analysis: dict,
    telegram_status: str,
    guard_status: str = "PASS",
    guard_reason: str = "",
) -> None:
    """Publish a normalized analysis payload with truthful guard status."""
    if not isinstance(record, dict) or not isinstance(analysis, dict):
        return
    classification = analysis.get("classificazione", {})
    categories = analysis.get("categorie", {})
    payload = {
        "timestamp": record.get("timestamp_utc"),
        "pair": record.get("pair"),
        "price": record.get("price"),
        "rsi": record.get("rsi"),
        "score": record.get("score"),
        "confluence": record.get("confluence"),
        "direction": record.get("direction", "NEUTRO"),
        "classification": record.get("level", "WATCH"),
        "reason": classification.get("motivo", ""),
        "counter_trend": bool(record.get("counter_trend", False)),
        "guard_rail": {"status": guard_status, "reason": guard_reason},
        "telegram": telegram_status,
        "categories": {
            "trend": record.get("trend", categories.get("trend", 50)),
            "momentum": record.get("momentum", categories.get("momentum", 50)),
            "setup": record.get("setup", categories.get("setup", 50)),
        },
        "weights": {
            "long": analysis.get("peso_long", 50),
            "short": analysis.get("peso_short", 50),
        },
        "strategies": [
            {key: result[key] for key in ("nome", "voto", "motivo", "attivo")}
            for result in analysis.get("risultati", [])
            if isinstance(result, dict) and all(key in result for key in ("nome", "voto", "motivo", "attivo"))
        ],
    }
    pending.append(payload)
    if segnale_crypto_binance.invia_dashboard(payload):
        segnale_crypto_binance.log.info("[%s] Dashboard ingest OK | telegram=%s", payload.get("pair", "?"), telegram_status)
    else:
        segnale_crypto_binance.log.warning("[%s] Dashboard ingest FAILED | telegram=%s", payload.get("pair", "?"), telegram_status)

def controlla_coppia_con_timing_guard(pair: str) -> None:
    """Compute once, then guard the same analysis before any live side effect."""
    analysis = signal_engine.analizza_coppia(pair)
    now = dt.datetime.now(dt.timezone.utc)
    candle_open = getattr(analysis.get("ctx"), "candle_open_time", None) or _expected_closed_candle_open(now, signal_engine.INTERVAL_MIN)
    if not candle_is_closed(candle_open, signal_engine.INTERVAL_MIN, now).accepted:
        return
    c = analysis["classificazione"]
    trade_plan = costruisci_trade_plan(analysis)
    last = segnale_crypto_binance.recupera_ultimo_alert_inviato(pair)
    last_key = None
    if last:
        last_key = (str(last.get("pair", pair)).upper(), str(last.get("candle_open_time", candle_open.isoformat())), str(last.get("direction", "NEUTRO")).upper(), float(last.get("score", 50)))
    signal_decision = should_emit_signal(
        pair,
        candle_open,
        c.get("direzione", "NEUTRO"),
        float(analysis["score"]),
        float(analysis["confluenza"]),
        last_key,
    )
    duplicate = bool(signal_decision.accepted and c.get("alert_automatico") and last
                     and segnale_crypto_binance.alert_duplicato(analysis, last))
    # Keep every analysis, including blocked signals. Attach eligibility to the
    # journal copy only, independent of dashboard delivery or Telegram settings.
    journal = dict(analysis, signal_candle_utc=candle_open.astimezone(dt.timezone.utc).isoformat(),
                   paper_eligible=bool(signal_decision.accepted and c.get("alert_automatico")
                                       and not duplicate and trade_plan))
    record = segnale_crypto_binance.registra_segnale_live(pair, journal, trade_plan)
    if not signal_decision.accepted:
        _ingest_dashboard(
            record,
            analysis,
            "BLOCKED",
            guard_status="BLOCKED",
            guard_reason=signal_decision.reason,
        )
        return
    if not c.get("alert_automatico"):
        _ingest_dashboard(
            record,
            analysis,
            "NOT_SENT",
            guard_status="WARN",
            guard_reason=str(c.get("motivo", "Alert automatico non autorizzato")),
        )
        return

    if duplicate:
        _ingest_dashboard(
            record,
            analysis,
            "BLOCKED",
            guard_status="BLOCKED",
            guard_reason="Segnale duplicato soppresso dal controllo anti-duplicati",
        )
        segnale_crypto_binance.log.info("[%s] ALERT GATE -> SUPPRESS DUPLICATE", pair)
        return

    if os.getenv("DASHBOARD_ONLY") == "1":
        _ingest_dashboard(record, analysis, "NOT_SENT")
        return
    testo = segnale_crypto_binance.costruisci_report(pair, analysis)
    telegram_status = "SENT" if segnale_crypto_binance.invia_telegram(testo, pair) else "FAILED"
    if telegram_status == "SENT":
        if isinstance(record, dict):
            record["trade_plan"] = trade_plan
        segnale_crypto_binance.registra_trade_telegram(record)
        segnale_crypto_binance.log.info("[%s] TELEGRAM -> SENT", pair)
    else:
        segnale_crypto_binance.log.warning("[%s] TELEGRAM -> FAILED", pair)
    _ingest_dashboard(record, analysis, telegram_status)


segnale_crypto_binance.controlla_coppia = controlla_coppia_con_timing_guard

def restore():
    if not snapshot.exists():
        return
    try:
        previous = json.loads(snapshot.read_text(encoding="utf8"))
        if not isinstance(previous, list) or not all(isinstance(x, dict) for x in previous):
            raise ValueError
    except (OSError, ValueError):
        segnale_crypto_binance.log.warning("Invalid dashboard snapshot")
        return
    pending.extend(previous[-200:])
    bot = segnale_crypto_binance
    if not bot.DASHBOARD_URL or not bot.DASHBOARD_INGEST_TOKEN:
        return
    try:
        response = requests.get(bot.DASHBOARD_URL + "/api/history", timeout=(5, 75))
        response.raise_for_status()
        history = response.json()
        if isinstance(history, list) and pending:
            response = requests.post(
                bot.DASHBOARD_URL + "/api/ingest",
                headers={"X-Dashboard-Token": bot.DASHBOARD_INGEST_TOKEN},
                json={"restore": pending}, timeout=(5, 20), allow_redirects=False,
            )
            response.raise_for_status()
            bot.log.info("Dashboard snapshot synchronized")
    except (requests.RequestException, ValueError):
        bot.log.warning("Dashboard unavailable during recovery")


def main():
    if signal_engine.MODALITA_TEST:
        if not segnale_crypto_binance.invia_telegram("Test Telegram Trading System"):
            raise SystemExit("Telegram test failed")
        return
    restore()
    for pair in segnale_crypto_binance.COPPIE_MONITORATE:
        try:
            controlla_coppia_con_timing_guard(pair)
        except Exception as exc:
            segnale_crypto_binance.log.exception("[%s] Errore controllo: %s", pair, exc)
    if pending:
        snapshot.parent.mkdir(exist_ok=True)
        snapshot.write_text(json.dumps(pending[-200:]), encoding="utf8")


if __name__ == "__main__":
    main()
