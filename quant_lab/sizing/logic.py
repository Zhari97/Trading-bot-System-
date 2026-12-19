"""Fixed inverse-volatility and equal-weight portfolios with a pre-trade size check."""
from __future__ import annotations

from math import sqrt

from paper_trading import DAY
from quant_lab.model import GROSS, MAX_WEIGHT, portfolio_risk
from quant_lab.regimes.sim import amount_for, rule_for
from quant_lab.selection.logic import capacity, covariance_matrix, local_decision

CAPITALS = (100,250,1000)
MANAGED = ("v34","equal")
ARMS = (*MANAGED,"raw_vol","raw_equal","legacy")
EPS = 1.e-10


def decision(data, t, currency):
    original = local_decision(data,t,currency)
    basket = original["universe"]
    cov = covariance_matrix(data,t,basket)
    budget = portfolio_risk(original["weights"]["regime"],cov)
    choices = []
    if budget:
        for i in range(len(basket),0,-1):
            names = basket[:i]
            shapes = {"v34":{p:1/sqrt(cov[p,p]) for p in names}, "equal":dict.fromkeys(names,1.)}
            sigma = {a:portfolio_risk(w,cov) for a,w in shapes.items()}
            target = min(budget, *(capacity(w,sigma[a]) for a,w in shapes.items()))
            weights = {a:{p:v*target/sigma[a] for p,v in w.items()} for a,w in shapes.items()}
            choices.append(dict(target=target,weights=weights))
    return dict(universe=basket,state=original["state"],budget=budget,choices=choices,
                legacy=original["weights"]["adaptive"])


def affordable(data, t, nav, limits, candidate):
    for weights in candidate["weights"].values():
        for p,w in weights.items():
            px = data[p][t-DAY]["close"]
            scale, least, minimum = rule_for(p,limits)
            units = amount_for(nav,w,scale,px)/scale
            if units < least or units*px < minimum:
                return False
    return True


def choose(data, t, nav, limits, step, arm):
    if arm not in ARMS:
        raise ValueError("Unknown strategy")
    if arm == "legacy":
        return step["legacy"]
    for row in step["choices"]:
        if arm not in MANAGED or affordable(data,t,nav,limits,row):
            return row["weights"]["v34" if arm in ("v34","raw_vol") else "equal"]
    return {}


def estimate(data, t, lots, nav, limits, cache):
    held = tuple(sorted(p for p,n in lots.items() if n))
    if not held:
        return 0., 0., 0.
    if held not in cache:
        cache[held] = covariance_matrix(data,t,held)
    cov = cache[held]
    if cov is None:
        return None, None, None
    weights = {p:lots[p]/rule_for(p,limits)[0]*data[p][t-DAY]["close"]/nav for p in held}
    return portfolio_risk(weights,cov), sum(weights.values()), max(weights.values())


def guard(data, t, lots, nav, limits, cache, budget, row):
    p, delta = row["pair"], row["change"]
    if delta <= 0:
        return None
    projected = {**lots,p:lots.get(p,0)+delta}
    risk,gross,largest = estimate(data,t,projected,nav,limits,cache)
    if risk is None:
        return "UNKNOWN_RISK"
    if risk > budget+EPS or largest > MAX_WEIGHT+EPS or gross > GROSS+EPS:
        return "RISK_CAP"
    return None
