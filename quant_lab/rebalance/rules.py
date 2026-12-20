"""Change only the liquidity prefix and the incremental buy guard."""
from quant_lab.sizing.logic import choose

POLICIES = {
    "trim": ("v34", True),
    "wait": ("raw_vol", True),
    "trim_only": ("v34", False),
    "full": ("raw_vol", False),
}
REFERENCES = {"trim":"v34", "full":"raw_vol"}


def targets(data, t, equity, limits, step, policy):
    selector, guarded = POLICIES[policy]
    return choose(data,t,equity,limits,step,selector), guarded
