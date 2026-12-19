"""One panel, three compositions, one ex ante risk target. Spot only."""
from __future__ import annotations

from math import isclose, isfinite
from statistics import fmean

from paper_trading import DAY
from quant_lab.brake.rules import DATES, EXTRA
from quant_lab.model import GROSS, MAX_WEIGHT, TOTAL_RISK, VOL_DAYS, dot, portfolio_risk
from quant_lab.regimes.logic import WINDOWS, closes, decide

EARLY = ("2017-01-02", "2018-12-31")
PERIODS = {**{"usd_"+k: ("USD", *window) for k,window in WINDOWS.items()},
           "usd_early": ("USD", *EARLY), **{"eur_"+k: ("EUR", *window) for k,window in WINDOWS.items()},
           "usd_extension": ("USD", *DATES[EXTRA])}
EXT = "usd_extension"
MATCHED = ("v33", "equal", "incumbent")
ARMS = (*MATCHED, "legacy", "steady")
TOL = 1.e-10


def local_decision(data, t, currency):
    if currency not in ("EUR", "USD") or any(not p.endswith(currency) for p in data):
        raise ValueError("Keep quote currencies separate")
    # V3.1 uses the USD suffix and the 'usd' field to identify local quote volume.
    # No FX conversion. Only remap for that call and immediately restore the names.
    if currency == "USD":
        return decide(data, t)
    raw = decide({p[:-3]+"USD": v for p,v in data.items()}, t)
    def local(weights):
        return {p[:-3]+currency: v for p,v in weights.items()}
    raw["universe"] = [p[:-3]+currency for p in raw["universe"]]
    raw["weights"] = {a:local(w) for a,w in raw["weights"].items()}
    if "mean_reversion" in raw["features"]:
        raw["features"]["mean_reversion"] = local(raw["features"]["mean_reversion"])
    return raw


def covariance_matrix(data, t, pairs):
    centered = {}
    for p in sorted(pairs):
        series = data[p]
        if not all(t-k*DAY in series for k in range(1, VOL_DAYS+2)):
            return None
        px = closes(series, t, VOL_DAYS+1)
        changes = [b/a-1 for a,b in zip(px, px[1:])]
        mean = fmean(changes)
        centered[p] = [r-mean for r in changes]
    return {(p,q): max(0., dot(x,y)) for p,x in centered.items() for q,y in centered.items()}


def capacity(shape, sigma):
    if not shape or sigma <= 0:
        return 0.
    return min(
        TOTAL_RISK, sigma*GROSS/sum(shape.values()), sigma*MAX_WEIGHT/max(shape.values()))


def common(data, t, currency):
    row = local_decision(data, t, currency)
    basket = row["universe"]
    momentum = {p: data[p][t-31*DAY]["close"]/data[p][t-366*DAY]["close"]-1 for p in basket}
    rank = sorted(basket, key=lambda p: (-momentum[p],p))
    top = rank[:(len(rank)+1)//2]
    base = row["weights"]["adaptive"]
    cov = covariance_matrix(data,t,basket)
    all_coins = dict.fromkeys(basket, 1.)
    shapes = {"v33": {p:float(p in top) for p in basket}, "equal":all_coins, "incumbent":base}
    sigma = {arm: portfolio_risk(w, cov) for arm,w in shapes.items()}
    target = min(sigma["incumbent"], *(capacity(w,sigma[a]) for a,w in shapes.items()))
    def scale(a, risk):
        factor = risk/sigma[a] if risk else 0.
        return {p:v*factor for p,v in shapes[a].items()}
    weights = {a: scale(a,target) for a in MATCHED}
    weights["legacy"] = base
    weights["steady"] = scale("equal", min(.04,capacity(all_coins,sigma["equal"])))
    risk = {a:portfolio_risk(w,cov) for a,w in weights.items()}
    for a,w in weights.items():
        if (not all(isfinite(x) and 0 <= x <= MAX_WEIGHT+TOL for x in w.values())
                or sum(w.values()) > GROSS+TOL or risk[a] > TOTAL_RISK+TOL
                or (a in MATCHED and not isclose(risk[a],target,abs_tol=TOL,rel_tol=0))):
            raise ValueError("Unsafe or unmatched target "+a)
    return dict(currency=currency, state=row["state"], universe=basket, top=top, momentum=momentum,
                weights=weights, risk=risk, target=target)
