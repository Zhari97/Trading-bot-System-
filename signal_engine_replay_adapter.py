"""Adapter between historical candles and the production signal engine.

Historical datasets contain closed candles only. The canonical candle contract
therefore treats the final historical row as semantic candle 1, while live
provider data treats its final row as candle 0 (forming).
"""
from __future__ import annotations

from candle_index import latest_closed_index
from signal_engine import ContestoMercato, analizza_contesto
from signal_quality_guard import applica_filtro_rsi
from trade_plan import costruisci_trade_plan


def analyze_closed_candles(candles: list[dict], pair: str = "HISTORICAL") -> dict | None:
    """Analyze the latest CLOSED candle with the production engine logic."""
    if len(candles) < 60:
        return None

    ctx = ContestoMercato(candles)
    # Historical input contains closed candles only: the final row is candle 1.
    ctx.i = latest_closed_index(candles, includes_forming=False)

    return analyze_production_context(ctx, pair)


def analyze_production_context(ctx, pair):
    analysis = applica_filtro_rsi(analizza_contesto(pair, ctx))
    plan = costruisci_trade_plan(analysis)
    if plan:
        analysis["trade_plan"] = plan
    return analysis


def historical_signal(candles: list[dict]) -> dict | None:
    """Return a compact signal record compatible with the replay harness."""
    analysis = analyze_closed_candles(candles)
    if not analysis:
        return None

    classification = analysis["classificazione"]
    if classification.get("livello") != "FORTE":
        return None

    plan = analysis.get("trade_plan")
    if not plan:
        return None

    return {
        "direction": plan["direction"],
        "entry": plan["entry"],
        "stop_loss": plan["stop_loss"],
        "take_profit": plan["take_profit"],
        "score": analysis["score"],
        "confluence": analysis["confluenza"],
        "level": classification["livello"],
        "entry_quality": plan["entry_quality"],
    }
