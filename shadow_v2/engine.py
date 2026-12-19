"""V2.0: deterministic decisions on closed candles and a contemporaneous public book."""
from __future__ import annotations

import math
from statistics import median

from paper_trading import STEP, epoch, iso
from signal_engine import ContestoMercato, calcola_ema
from trade_plan import costruisci_trade_plan, ENTRY_ZONE_PCT

WINDOW = 672
VERSION = "2.0"
BOOK_LEVELS = 25
MAX_SPREAD_BPS = 5
MIN_DEPTH_USD = 5000
MIN_TURNOVER_USD = 50000
MIN_REL_VOLUME = 1.5


class Unavailable(ValueError):
    """Inputs unsuitable for either arm of the paired experiment."""


def closed_history(bars, t):
    if t % STEP or len(bars) < WINDOW:
        raise Unavailable("SHORT_HISTORY")
    closed = [b for b in bars if b["ts"] <= t][-WINDOW:]
    if len(closed) != WINDOW:
        raise Unavailable("SHORT_HISTORY")
    for i, b in enumerate(closed):
        if b["ts"] != t - (WINDOW-1-i)*STEP:
            raise Unavailable("MISSING_BAR")
        prices = [b[k] for k in ("open", "high", "low", "close")]
        if (not all(math.isfinite(x) and x > 0 for x in prices) or min(prices) != b["low"]
                or max(prices) != b["high"] or not math.isfinite(b["volume"]) or b["volume"] < 0):
            raise Unavailable("INVALID_BAR")
    return closed


def aggregate(bars, count):
    """Group contiguous input on UTC edges. Drop both incomplete ends."""
    offset = (-int(bars[0]["ts"] // STEP)) % count
    out = []
    for i in range(offset, len(bars)-count+1, count):
        group = bars[i:i+count]
        if any(b["ts"] != group[0]["ts"] + j*STEP for j, b in enumerate(group)):
            raise Unavailable("MISSING_BAR")
        out.append({"ts": group[0]["ts"], "open": group[0]["open"], "close": group[-1]["close"],
                    "high": max(b["high"] for b in group), "low": min(b["low"] for b in group),
                    "volume": sum(b["volume"] for b in group)})
    return out


def ranges(bars):
    return [max(b["high"], prev["close"]) - min(b["low"], prev["close"])
            for prev, b in zip(bars, bars[1:])]


def trend(bars):
    prices = [b["close"] for b in bars]
    fast, slow = calcola_ema(prices, 8), calcola_ema(prices, 21)
    distance = fast[-1] - slow[-1]
    slope = fast[-1] - fast[-4]
    atr = sum(ranges(bars[-15:])) / 14
    path = sum(abs(a-b) for a, b in zip(prices[-13:-1], prices[-12:]))
    return {"gap_atr": distance / atr if atr else 0.0,
            "slope": slope, "above_fast": prices[-1] - fast[-1],
            "efficiency": abs(prices[-1]-prices[-13]) / path if path else 0.0,
            "last_open": iso(bars[-1]["ts"])}


def quote_metrics(book, now):
    if not math.isfinite(book["received"]) or not 0 <= now-book["received"] <= 10:
        raise Unavailable("STALE_BOOK")
    levels = {}
    for side in ("asks", "bids"):
        quotes = [(float(r[0]), float(r[1])) for r in book[side][:BOOK_LEVELS]]
        if not quotes or any(not math.isfinite(v) or v <= 0 for row in quotes for v in row):
            raise Unavailable("INVALID_BOOK")
        prices = [q[0] for q in quotes]
        if prices != sorted(set(prices), reverse=side == "bids"):
            raise Unavailable("UNORDERED_BOOK")
        touch = prices[0]
        depth = sum(px*qty for px, qty in quotes if abs(px-touch) <= touch*.001)
        if not math.isfinite(depth):
            raise Unavailable("INVALID_BOOK")
        levels[side] = touch, depth
    ask, ask_value = levels["asks"]
    bid, bid_value = levels["bids"]
    if ask <= bid:
        raise Unavailable("CROSSED_BOOK")
    return {"bid": bid, "ask": ask, "spread_bps": 20000*(ask-bid)/(ask+bid),
            "bid_usd": bid_value, "ask_usd": ask_value, "received": book["received"]}


def setup(bars):
    hourly, four = trend(aggregate(bars, 4)), trend(aggregate(bars, 16))
    last, prior = bars[-1], bars[-25:-1]
    px = last["close"]
    tr = ranges(bars[-26:])
    prior_vol = median(b["volume"] for b in prior)
    turnover = median(b["close"] * b["volume"] for b in prior)
    rv = last["volume"]/prior_vol if prior_vol else 0
    atr_pct = sum(tr[-14:])/14/px*100
    shock = tr[-1] > 3*median(tr[:-1])
    direction = 1 if four["gap_atr"] > 0 else -1
    volatile = atr_pct > 2 or shock
    sideways = abs(four["gap_atr"]) < .30 or four["efficiency"] < .25 or four["slope"]*direction <= 0
    regime = ("EXTREME" if volatile else "RANGE" if sideways else
              "UP" if direction == 1 else "DOWN")
    aligned = all(hourly[k]*direction > 0 for k in ("gap_atr", "slope", "above_fast"))
    level = (max(b["high"] for b in prior[-8:]) if direction == 1 else
             min(b["low"] for b in prior[-8:]))
    height = last["high"] - last["low"]
    strength = ((px-last["low"] if direction == 1 else last["high"]-px) / height if height else 0)
    breakout = (px-level)*direction > 0 and (px-last["open"])*direction > 0 and strength >= .65
    checks = [
        ("EXTREME", volatile), ("RANGE", sideways), ("HOUR_DISAGREES", not aligned),
        ("NO_BREAKOUT", not breakout), ("LOW_VOLUME", rv < MIN_REL_VOLUME),
        ("LOW_TURNOVER", turnover < MIN_TURNOVER_USD)]
    facts = {"regime": regime, "hour": hourly, "four_hours": four, "atr_pct": atr_pct,
             "rel_volume": rv, "turnover_usd": turnover, "breakout_level": level,
             "close_strength": strength, "hour_aligned": aligned, "breakout": breakout}
    return next((name for name, failed in checks if failed), None), facts


def decide(pair, bars, t, now, book):
    if not t+STEP < now < t+2*STEP:
        raise Unavailable("OUTSIDE_WINDOW")
    history = closed_history(bars, t)
    if book["received"] < t+STEP:
        raise Unavailable("STALE_BOOK")
    quote = quote_metrics(book, now)
    reason, facts = setup(history)
    price = history[-1]["close"]
    long = facts["regime"] == "UP"
    touch = quote["ask" if long else "bid"]
    if not reason:
        if quote["spread_bps"] > MAX_SPREAD_BPS:
            reason = "WIDE_SPREAD"
        elif min(quote["bid_usd"], quote["ask_usd"]) < MIN_DEPTH_USD:
            reason = "SHALLOW_BOOK"
        elif abs(touch-price) > price * ENTRY_ZONE_PCT:
            reason = "QUOTE_OUTSIDE_ZONE"
    result = {"pair": pair, "signal_candle_utc": iso(t), "timestamp_utc": iso(now),
              "price": price, "direction": "NEUTRO", "level": "NO TRADE", "paper_eligible": False,
              "trade_plan": None, "reason": reason or "ACCEPTED", "features": facts, "quote": quote}
    if not reason:
        side = "LONG" if long else "SHORT"
        ctx = ContestoMercato(history)
        ctx.i = len(history) - 1
        # The legacy helper labels entry quality from the directional votes. The
        # values here encode the two passed conditions, never an estimated probability.
        vote = 100 if long else 0
        plan = costruisci_trade_plan({"prezzo": price, "ctx": ctx,
                    "classificazione": {"livello": "FORTE", "direzione": side},
                    "categorie": {"trend": vote, "momentum": vote}})
        if not plan:
            raise ValueError("Missing V2 plan")
        result.update(level="FORTE", direction=side, paper_eligible=True, trade_plan=plan)
    return result
