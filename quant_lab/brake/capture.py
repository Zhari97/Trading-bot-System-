"""Public prices only. Re-use the exact V3.1 inputs and capture non-Monday executions."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from kraken_data import REST, normalize
from paper_trading import DAY, STEP, iso
from quant_lab.brake.rules import DATES, EXTRA
from quant_lab.regimes.capture import HASHES, QUARTERS, SOURCE, archive, load, members, pack
from quant_lab.regimes.logic import BTC, WEEK, WINDOWS, midnight, panel

AUX = Path("brake-inputs")
H4 = 4*3600
FIRST, LAST = map(midnight, DATES[EXTRA])
ALL_DAYS = {d for a, b in WINDOWS.values() for d in range(midnight(a), midnight(b), DAY)}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def series(rows):
    # The 04:00 opening is independent of later bars on the same day.
    days, opens = {}, {}
    for d in range(FIRST, LAST+1, DAY):
        trade = rows.get(d+H4)
        if trade and trade["volume"] > 0:
            opens[d] = trade["open"]
        if d == LAST:
            break
        bars = [rows.get(d+k*H4) for k in range(6)]
        if all(r and r["volume"] > 0 for r in bars):
            end = bars[-1]["close"]
            days[d] = [end, end*sum(r["volume"] for r in bars)]
    return days, opens


def recent(client, data):
    basket = panel(data, FIRST)
    if len(basket) != 10 or BTC not in basket:
        raise ValueError("Initial basket changed")
    result = {}
    for p in basket:
        time.sleep(1.2)
        r = client.get(REST, params={"pair": p, "interval": 240, "since": FIRST-H4}, timeout=30)
        r.raise_for_status()
        payload = r.json()
        if payload.get("error"):
            raise ValueError(f"{p} public OHLC not available: {payload['error']}")
        rows, = (v for k, v in payload["result"].items() if k != "last")
        cut = int(time.time())//H4*H4
        raw = [normalize(row, 6) for row in rows[:-1]
               if FIRST <= int(row[0]) <= LAST+H4 and int(row[0])+H4 <= cut]
        bars = {r["ts"]: r for r in raw}
        if (len(bars) != len(raw) or any(t % H4 for t in bars)
                or not bars or min(bars) > FIRST or max(bars) < LAST+H4):
            raise ValueError("Short or malformed 4h history "+p)
        days, opens = series(bars)
        result[p] = {"days": days, "opens": opens}
        print(p, "complete days", len(days), "execution bars", len(opens), flush=True)
    return result


def intraday(client, data, names):
    # Preserve the Monday quotes in the frozen account exactly.
    out = {p: {} for p in names}
    compared = 0
    for name in HASHES:
        lo, hi = (map(midnight, QUARTERS[name][:2]) if name != "full"
                  else (midnight("2019-01-07"), midnight("2026-01-01")))
        print("Checking original archive", name, flush=True)
        with archive(client, name) as f, zipfile.ZipFile(f) as z:
            index = members(z)[15]
            for p in names:
                if p not in index:
                    continue
                prev = None
                with z.open(index[p]) as raw:
                    for line in csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig")):
                        if not line or line[0].lower() == "timestamp":
                            continue
                        t = int(line[0])
                        d = t//DAY*DAY
                        if (not lo <= t < hi or d not in ALL_DAYS or d not in data[p]
                                or not STEP <= t-d <= 4*STEP):
                            continue
                        if prev is not None and t <= prev:
                            raise ValueError("Unsorted prices")
                        prev = t
                        if d in out[p]:
                            continue
                        bar = normalize(line, 5)
                        if bar["volume"] > 0:
                            out[p][d] = [t, bar["open"]]
    for p, rows in out.items():
        for d in sorted(ALL_DAYS):
            if (d-FIRST) % WEEK == 0:
                known = data[p].get(d, {}).get("fill")
                actual = rows.pop(d, None)
                if known:
                    if actual != known:
                        raise ValueError("Monday mismatch "+p)
                    compared += 1
    print("Matched prior Monday quotes", compared, flush=True)
    return out, compared


def collect(source=SOURCE, out=AUX, snapshot=None):
    data, meta = load(source)
    controls = json.loads((Path(__file__).parents[1]/"regimes"/"locked.json").read_text())
    if meta != controls:
        raise ValueError("V3.1 source identity failed")
    out.mkdir(exist_ok=True, parents=True)
    with requests.Session() as client:
        client.mount("https://", HTTPAdapter(max_retries=Retry(total=4, backoff_factor=2,
                                                              status_forcelist=(429, 500, 502, 503, 504))))
        ext = snapshot.read_bytes() if snapshot else pack(recent(client, data))
        (out/"extension.json").write_bytes(ext)
        fills, count = intraday(client, data, meta["ever_selected"])
    prices = pack(fills)
    (out/"intraday.json").write_bytes(prices)
    info = {"original": meta["sha256"], "extension": digest(ext), "intraday": digest(prices),
            "overlap": count, "added": sum(len(rows) for rows in fills.values()),
            "source": REST, "first": iso(FIRST), "last": iso(LAST),
            "assembled_at": datetime.now(timezone.utc).isoformat()}
    (out/"manifest.json").write_text(json.dumps(info, indent=2)+"\n")
    print(info)


def inputs(source=SOURCE, aux=AUX):
    data, meta = load(source)
    info = json.loads((aux/"manifest.json").read_text())
    ext = (aux/"extension.json").read_bytes()
    prices = (aux/"intraday.json").read_bytes()
    locked = json.loads((Path(__file__).parents[1]/"regimes"/"locked.json").read_text())
    if (meta != locked or info["original"] != meta["sha256"] or digest(prices) != info["intraday"]
            or digest(ext) != info["extension"]):
        raise ValueError("Mixed data snapshots")
    for p, values in json.loads(prices).items():
        for k, fill in values.items():
            t = int(k)
            if t not in ALL_DAYS or (t-FIRST) % WEEK == 0 or "fill" in data[p][t]:
                raise ValueError("Attempt to replace frozen quote")
            data[p][t]["fill"] = fill
    earlier, fresh = data, {}
    prices4h = {}
    captured = json.loads(ext)
    if set(captured) != set(panel(earlier, FIRST)):
        raise ValueError("Different extension starting universe")
    for p, values in captured.items():
        history = {d: r for d, r in earlier[p].items() if d < FIRST}
        for day, (price, usd) in values["days"].items():
            if not FIRST <= int(day) < LAST:
                raise ValueError("Outside extension")
            history[int(day)] = {"close": price, "usd": usd}
        fresh[p] = history
        prices4h[p] = {int(day): [int(day)+H4, price] for day, price in values["opens"].items()}
    return earlier, fresh, prices4h, meta["rules"], info


if __name__ == "__main__":
    collect()
