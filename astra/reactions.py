"""Movimento del prezzo dopo una notizia. Misura un'associazione, non una causa."""
from __future__ import annotations

import statistics

from astra.prices import STEP

HORIZONS = {"15m": 1, "1h": 4, "4h": 16}
BASELINE = 96  # 24 ore di candele precedenti


def reaction(candles, published_at, horizon):
    """None finche' i dati non sono completi.

    Riferimento: chiusura dell'ultima candela terminata prima della notizia.
    Arrivo: chiusura della prima candela terminata dopo published_at + durata.
    La "normalita'" usa solo candele precedenti alla notizia.
    """
    closes = {c["ts"]: c["close"] for c in candles}
    steps = HORIZONS[horizon]
    start = published_at // STEP * STEP - STEP
    end = -(-(published_at + steps * STEP) // STEP) * STEP - STEP
    if start not in closes or end not in closes:
        return None
    span = (end - start) // STEP
    move = (closes[end] / closes[start] - 1) * 100
    past = [abs(closes[t] / closes[t - span * STEP] - 1) * 100
            for t in (start - i * STEP for i in range(BASELINE))
            if t in closes and t - span * STEP in closes]
    if len(past) < BASELINE // 2:
        return None
    usual = statistics.median(past)
    return {"horizon": horizon, "return_pct": round(move, 4),
            "usual_abs_pct": round(usual, 4),
            "ratio": round(abs(move) / usual, 2) if usual else None}
