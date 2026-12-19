"""Public Kraken bars only. Fixed EUR universe, dates and availability checks."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from kraken_data import REST, normalize
from paper_trading import DAY, iso
from quant_lab.brake.capture import H4
from quant_lab.regimes.capture import pack
from quant_lab.regimes.logic import WEEK, midnight

PAIRS = ("XBTEUR","ETHEUR","XRPEUR","SOLEUR","ZECEUR","ADAEUR","LINKEUR","SUIEUR","UNIEUR","NEAREUR")
START = midnight("2026-12-21")
END = START+13*WEEK
BASE = midnight("2026-12-19")
FIRST = START-366*DAY
SEED = Path(__file__).with_name("seed.json")
WEEKS = tuple(range(START,END+1,WEEK))


def checked(payload, interval, begin, until, now):
    if payload.get("error"):
        raise ValueError(f"Kraken returned {payload['error']}")
    rows, = (v for k,v in payload["result"].items() if k != "last")
    closed = {}
    # Kraken always appends the ongoing bar. Never consult its price.
    for raw in rows[:-1]:
        t = int(raw[0])
        if begin <= t < until and t+interval <= now:
            if t%interval or t in closed:
                raise ValueError("Duplicate or off-grid bar")
            bar = normalize(raw,6)
            if bar["volume"] > 0:
                closed[t] = bar
    if not closed or min(closed)>begin or max(closed)<until-interval:
        raise ValueError("Incomplete public history at the requested boundaries")
    return closed


def request(interval, begin, until):
    now = int(time.time())
    if until > now or (until-begin)//interval > 719:
        raise ValueError("Requested bars are not available")
    with requests.Session() as client:
        client.mount("https://", HTTPAdapter(max_retries=Retry(total=4,backoff_factor=2,
                                                              status_forcelist=(429,500,502,503,504))))
        for pair in PAIRS:
            time.sleep(1.2)
            r = client.get(REST, params={"pair":pair,"interval":interval//60,"since":begin-interval},
                           timeout=(10,45))
            r.raise_for_status()
            bars = checked(r.json(),interval,begin,until,now)
            print(pair,len(bars),"closed bars",flush=True)
            yield pair,bars


def capture():
    seed = {}
    for pair,bars in request(DAY,FIRST,BASE):
        seed[pair] = [[bars[d]["close"],bars[d]["close"]*bars[d]["volume"]] if d in bars else None
                      for d in range(FIRST,BASE,DAY)]
    if None in seed["XBTEUR"]:
        raise ValueError("Missing daily BTC history")
    raw = pack(seed)
    folder = Path("sizing-seed")
    folder.mkdir(exist_ok=True)
    (folder/"seed.json").write_bytes(raw)
    print("EUR snapshot",iso(FIRST),iso(BASE),hashlib.sha256(raw).hexdigest(),flush=True)


def collect(t):
    if t not in WEEKS:
        raise ValueError("Not a scheduled Monday")
    out = {}
    for pair,bars in request(H4,BASE,t+2*H4):
        days = {}
        for d in range(BASE,t,DAY):
            bars_d = [bars.get(k) for k in range(d,d+DAY,H4)]
            if all(bars_d):
                close = bars_d[-1]["close"]
                days[str(d)] = [close,close*sum(x["volume"] for x in bars_d)]
        opens = {str(d):bars[d+H4]["open"] for d in range(START,t+1,WEEK) if d+H4 in bars}
        out[pair] = {"days":days,"opens":opens}
    return out


if __name__ == "__main__":
    capture()
