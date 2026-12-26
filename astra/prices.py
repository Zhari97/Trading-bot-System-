"""Candele a 15 minuti confrontate fra piu' exchange (solo endpoint pubblici)."""
from __future__ import annotations

import math
import statistics

import requests

STEP = 900
ASSETS = ("BTC", "ETH", "SOL", "XRP")
# Scarto massimo del prezzo di chiusura dalla mediana. Valore provvisorio, da tarare.
MAX_DEVIATION = 0.005
FIELDS = ("open", "high", "low", "close")


def _candle(ts, o, h, l, c, v):
    candle = {"ts": int(ts), "open": float(o), "high": float(h), "low": float(l),
              "close": float(c), "volume": float(v)}
    prices = [candle[k] for k in FIELDS]
    if (candle["ts"] % STEP or not all(math.isfinite(x) and x > 0 for x in prices)
            or not math.isfinite(candle["volume"]) or candle["volume"] < 0
            or max(prices) != candle["high"] or min(prices) != candle["low"]):
        raise ValueError(f"candela non valida: {ts}")
    return candle


def parse_kraken(payload):
    if payload.get("error"):
        raise ValueError(payload["error"])
    key, = [k for k in payload["result"] if k != "last"]
    return [_candle(r[0], r[1], r[2], r[3], r[4], r[6]) for r in payload["result"][key]]


def parse_coinbase(rows):
    # Ordine Coinbase: time, low, high, open, close, volume (dalla piu' recente).
    return sorted((_candle(r[0], r[3], r[2], r[1], r[4], r[5]) for r in rows), key=lambda c: c["ts"])


def parse_binance(rows):
    # openTime in millisecondi. Coppia in USDT, non in USD.
    return [_candle(int(r[0]) // 1000, r[1], r[2], r[3], r[4], r[5]) for r in rows]


def _get(url, params):
    response = requests.get(url, params=params, timeout=15,
                            headers={"User-Agent": "astra-research/0.1"})
    response.raise_for_status()
    return response.json()


def fetch_kraken(asset):
    pair = "XBTUSD" if asset == "BTC" else asset + "USD"
    return parse_kraken(_get("https://api.kraken.com/0/public/OHLC", {"pair": pair, "interval": 15}))


def fetch_coinbase(asset):
    return parse_coinbase(_get(f"https://api.exchange.coinbase.com/products/{asset}-USD/candles",
                               {"granularity": STEP}))


def fetch_binance(asset):
    return parse_binance(_get("https://data-api.binance.vision/api/v3/klines",
                              {"symbol": asset + "USDT", "interval": "15m", "limit": 300}))


SOURCES = {"kraken": fetch_kraken, "coinbase": fetch_coinbase, "binance": fetch_binance}


def consensus(by_source, now, max_deviation=MAX_DEVIATION):
    """Candele chiuse su cui concordano almeno due fonti.

    Restituisce (candele, stato). Stato "SOSPESA" se manca il consenso
    sull'ultima candela chiusa: in quel caso la coppia non va usata.
    """
    index = {name: {c["ts"]: c for c in candles if c["ts"] + STEP <= now}
             for name, candles in by_source.items()}
    result = []
    for ts in sorted(set().union(*index.values())) if index else []:
        rows = {name: bars[ts] for name, bars in index.items() if ts in bars}
        if len(rows) < 2:
            continue
        middle = statistics.median(r["close"] for r in rows.values())
        good = {n: r for n, r in rows.items() if abs(r["close"] / middle - 1) <= max_deviation}
        if len(good) < 2:
            continue
        candle = {"ts": ts, **{k: statistics.median(r[k] for r in good.values()) for k in FIELDS}}
        candle["sources"] = sorted(good)
        candle["excluded"] = sorted(set(rows) - set(good))
        result.append(candle)
    expected = int(now) // STEP * STEP - STEP
    fresh = bool(result) and result[-1]["ts"] == expected
    return result, "OK" if fresh else "SOSPESA"
