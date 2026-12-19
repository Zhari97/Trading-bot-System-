"""Point-in-time universe, regime decisions and sideways-market allocation."""
from __future__ import annotations

from math import sqrt
from statistics import median, stdev, fmean

from paper_trading import DAY, epoch
from quant_lab.model import DAILY_USD, allocate

BTC = "XBTUSD"
EXCLUDE = frozenset("""
USD EUR GBP AUD CAD CHF JPY BRL NZD MXN TRY SEK HKD AED
USDC USDT USDG USDE USDS PYUSD TUSD USDP DAI UST USTC FDUSD SUSD BUSD USDQ
USDD GUSD FRAX LUSD CRVUSD RLUSD USDR EURT EURC EURQ EURS EUROP EURI EURR
XAUT PAXG XAU XAG WBTC TBTC KBTC WETH STETH WSTETH
""".split())
WEEK = 7*DAY
WINDOWS = {
    "earlier": ("2019-01-07", "2022-01-03"),
    "development": ("2022-01-03", "2025-06-30"),
    "recent": ("2025-07-07", "2026-09-28"),
}
ARMS = ("adaptive", "regime", "half", "v30", "full")
SCENARIOS = {"standard": .0045, "double": .009, "venue": .0045}


def midnight(date):
    return int(epoch(date+"T00:00:00Z"))


def panel(data, t):
    volumes = {}
    for pair, series in data.items():
        if not pair.endswith("USD") or pair[:-3] in EXCLUDE or t-DAY not in series:
            continue
        if t-366*DAY not in series:
            continue
        recent = [series.get(t-k*DAY) for k in range(1, 31)]
        if not all(recent):
            continue
        value = median(d["usd"] for d in recent)
        if value < DAILY_USD or any(t-k*DAY not in series for k in range(31, 366)):
            continue
        prices = [series[t-k*DAY]["close"] for k in range(61, 0, -1)]
        if stdev(b/a-1 for a, b in zip(prices, prices[1:]))*sqrt(365) > 1e-12:
            volumes[pair] = value
    return sorted(volumes, key=lambda p: (-volumes[p], p))[:10]


def closes(series, t, n):
    return [series[t-i*DAY]["close"] for i in range(n, 0, -1)]


def classify(data, t, pairs):
    btc = data.get(BTC, {})
    if not pairs or any(t-k*DAY not in btc for k in range(1, 201)):
        return "missing", {}
    prices = closes(btc, t, 200)
    above = sum(data[p][t-DAY]["close"] > fmean(closes(data[p], t, 200)) for p in pairs)
    vol = stdev(b/a-1 for a, b in zip(prices[-21:-1], prices[-20:]))*sqrt(365)
    week = prices[-1]/prices[-8]-1
    breadth = above/len(pairs)
    avg = fmean(prices)
    if week <= -.15 or vol >= 1:
        state = "stress"
    elif prices[-1] > avg and breadth >= .6:
        state = "up"
    elif prices[-1] < avg and breadth <= .4:
        state = "down"
    else:
        state = "mixed"
    return state, dict(btc_week=week, btc_vol=vol, breadth=breadth, btc_to_mean=prices[-1]/avg-1)


def revert(prices):
    prev = prices[-21:-1]
    sigma = stdev(prev)
    if not sigma:
        return 0.
    return max(-1., min(1., (fmean(prev)-prices[-1])/(2*sigma)))


def decide(data, t):
    if t % DAY:
        raise ValueError("Decision requires UTC midnight")
    pairs = panel(data, t)
    original = allocate({p: data[p] for p in pairs}, t)
    full = original["weights"]["risk"]
    state, info = classify(data, t, pairs)
    scale = {"up": 1., "mixed": .5}.get(state, 0.)
    regime = {p: scale*w for p, w in full.items()}
    active = dict(regime)
    if state == "mixed":
        scores = {p: revert(closes(data[p], t, 21)) for p in pairs}
        avg = sum(scores[p]*w for p, w in full.items())/sum(full.values())
        active = {p: w*(1+.25*(scores[p]-avg)) for p, w in regime.items()}
        info["mean_reversion"] = scores
    return {"state": state, "features": info, "universe": pairs,
            "weights": {"adaptive": active, "regime": regime, "half": {p: .5*w for p, w in full.items()},
                        "v30": original["weights"]["trend"], "full": full}}
