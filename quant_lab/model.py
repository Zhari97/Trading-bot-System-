"""Ex ante spot allocation. All weights are fractions of portfolio equity."""
from __future__ import annotations

from math import copysign, sqrt
from statistics import median

from paper_trading import DAY

HORIZONS = (30, 90, 365)
VOL_DAYS = 60
MAX_WEIGHT = .05
DAILY_USD = 1_000_000
RISK_PER_ASSET = .025
TOTAL_RISK = .08
GROSS = .25
ARMS = ("trend", "risk", "matched")


def stats(series, decision):
    days = [series.get(decision-i*DAY) for i in range(max(HORIZONS)+1, 0, -1)]
    if not all(days):
        return "history", None
    if median(d["usd"] for d in days[-30:]) < DAILY_USD:
        return "liquidity", None
    px = [d["close"] for d in days]
    r = [b/a-1 for a, b in zip(px[-VOL_DAYS-1:-1], px[-VOL_DAYS:])]
    mu = sum(r)/len(r)
    centered = [x-mu for x in r]
    sigma = sqrt(dot(centered, centered))
    if sigma <= 1e-12:
        return "flat", None
    moves = [px[-1]/px[-1-n]-1 for n in HORIZONS]
    score = sum(copysign(1, x) if x else 0 for x in moves)/len(moves)
    return "eligible", {"score": max(score, 0), "returns": moves, "vol": sigma,
                        "centered": centered, "base": min(MAX_WEIGHT, RISK_PER_ASSET/sigma)}


def dot(x, y):
    return sum(a*b for a, b in zip(x, y, strict=True))*365/(VOL_DAYS-1)


def portfolio_risk(weights, cov):
    return sqrt(sum(w*v*cov[p, q] for p, w in weights.items() for q, v in weights.items()))


def limit(weights, cov):
    vol = portfolio_risk(weights, cov)
    shrink = max(1., sum(weights.values())/GROSS, vol/TOTAL_RISK)
    return {p: w/shrink for p, w in weights.items()}


def allocate(data, decision):
    """Pure decision function. Never reads the execution day or later observations."""
    if decision % DAY:
        raise ValueError("Only at midnight UTC")
    factors, reasons = {}, {}
    for p in sorted(data):
        reasons[p], row = stats(data[p], decision)
        if row:
            factors[p] = row
    cov = {(p, q): max(0., dot(a["centered"], b["centered"]))
           for p, a in factors.items() for q, b in factors.items()}
    raw = {p: a["base"] for p, a in factors.items()}
    trend = limit({p: w*factors[p]["score"] for p, w in raw.items()}, cov)
    ratio = sum(trend.values())/sum(raw.values()) if raw else 0
    goals = {"trend": trend, "risk": limit(raw, cov), "matched": {p: w*ratio for p, w in raw.items()}}
    for a in factors.values():
        del a["centered"]
    return {"weights": goals, "reasons": reasons, "factors": factors,
            "risk": {arm: portfolio_risk(w, cov) for arm, w in goals.items()}}
