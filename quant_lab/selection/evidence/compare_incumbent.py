"""Exploratory V3.1 vs equal weights. Run as a module from the research root."""
import csv
from math import prod
from pathlib import Path

from quant_lab.evaluate import dump, paired
from quant_lab.selection.logic import PERIODS, EXT

ROOT = Path(__file__).parent


def contrast(series):
    a,b = ([float(row[k]) for row in series] for k in ("incumbent","equal"))
    diff = 100*(prod(1+v for v in a)-prod(1+v for v in b))
    return dict(net_difference_pp=diff, **paired(a,b))


def run():
    output = {}
    for key in PERIODS:
        if key == EXT:
            continue
        with (ROOT/f"{key}.csv").open() as f:
            output[key] = contrast(list(csv.DictReader(f)))
    dump(ROOT/"incumbent.json",dict(exploratory=True,intervals=output))


if __name__ == "__main__":
    run()
