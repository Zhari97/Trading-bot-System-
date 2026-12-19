"""Public market data only. Do not select historic assets using today's listings."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import tempfile
import zipfile
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from direction_study.capture import FULL_SHA, whole_archive
from kraken_data import BASE
from paper_trading import DAY, STEP, iso
from quant_lab.regimes.logic import BTC, WEEK, WINDOWS, midnight, panel

SOURCE = Path("regime-inputs")
QUARTERS = {
    "2026Q1": ("2026-01-01", "2026-04-01", "9e0e2d35fcacb0281951ebd5863ec118fd1c30f551b22470021ffcd8c5e49ff4"),
    "2026Q2": ("2026-04-01", "2026-07-01", "13f1c914f04c047761ea83ef4574abfc4d9e13f03297e625f3efa40e958179f8"),
    "2026Q3": ("2026-07-01", "2026-10-01", "96daae63c7b3acb522892e1f602f9c564d1a3fb659089d9b0699282f30d41226"),
}
HASHES = {"full": FULL_SHA, **{k: row[2] for k, row in QUARTERS.items()}}
DAYS = {d for a, b in WINDOWS.values() for d in range(midnight(a), midnight(b)+1, WEEK)}


@contextmanager
def archive(client, name):
    if name == "full":
        with whole_archive(client) as f:
            yield f
        return
    with tempfile.TemporaryFile() as f, client.get(BASE+name+".zip", stream=True, timeout=(15, 120)) as r:
        r.raise_for_status()
        digest = hashlib.sha256()
        for block in r.iter_content(2**20):
            digest.update(block)
            f.write(block)
        if digest.hexdigest() != HASHES[name]:
            raise ValueError(f"Bad digest {name}")
        f.seek(0)
        yield f


def sym(name):
    return {"BTCUSD": "XBTUSD", "DOGEUSD": "XDGUSD"}.get(name, name)


def members(z):
    catalog = {15: {}, 1440: {}}
    for inf in z.infolist():
        m = re.fullmatch(r"([A-Z0-9]{1,18}USD)_(15|1440)\.CSV", Path(inf.filename).name.upper())
        if not m or "__MACOSX" in inf.filename:
            continue
        p, step = sym(m[1]), int(m[2])
        if p in catalog[step] or inf.file_size > 120_000_000:
            raise ValueError("Unexpected member "+p)
        catalog[step][p] = inf
    if BTC not in catalog[1440] or BTC not in catalog[15]:
        raise ValueError("Missing daily or intraday data")
    return catalog


def read(z, member, lower, upper, grid):
    with z.open(member) as f:
        last = None
        for line in csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig")):
            if not line or line[0].lower() == "timestamp":
                continue
            t = int(line[0])
            if not lower <= t < upper:
                continue
            if (last is not None and t <= last) or t % grid:
                raise ValueError(f"Bad timestamp {member.filename} {t}")
            last = t
            if grid == STEP and (t//DAY*DAY not in DAYS or not STEP <= t%DAY <= 4*STEP):
                continue
            volume = float(line[5])
            if not volume:
                continue
            price = float(line[4 if grid == DAY else 1])
            if not isfinite(price*volume) or price <= 0 or volume < 0:
                raise ValueError(f"Bad values {member.filename} {t}")
            yield t, price, volume


def append_segment(stream, lo, hi, data, selected):
    with zipfile.ZipFile(stream) as z:
        index = members(z)
        print("USD members", {k: len(v) for k, v in index.items()}, flush=True)
        for p, inf in sorted(index[1440].items()):
            series = data.setdefault(p, {})
            for t, px, vol in read(z, inf, lo, hi, DAY):
                if t in series:
                    raise ValueError("Overlapping days")
                series[t] = {"close": px, "usd": px*vol}
        new = [d for d in sorted(DAYS) if lo <= d < hi]
        if not new or min(data[BTC]) > new[0]-366*DAY or max(data[BTC]) < max(new):
            raise ValueError("Insufficient reference coverage")
        # Only fetch intraday prices for the union of past and current weekly baskets.
        # This optimization never participates in deciding which symbols are eligible.
        for d in new:
            selected.update(panel(data, d))
        print("Potential fill histories", len(selected), flush=True)
        counts = Counter()
        for p in sorted(selected):
            if p not in index[15]:
                counts["absent_15m_member"] += 1
                continue
            for t, px, _ in read(z, index[15][p], lo, hi, STEP):
                day = data[p].get(t//DAY*DAY)
                if day is not None and "fill" not in day:
                    day["fill"] = [t, px]
                    counts["fills_available"] += 1
        return {"daily_usd_members": len(index[1440]), **counts}


def limits(client, selected):
    r = client.get("https://api.kraken.com/0/public/AssetPairs", timeout=(10, 40))
    r.raise_for_status()
    payload = r.json()
    if payload.get("error"):
        raise ValueError("Public pair metadata unavailable")
    result = {}
    for value in payload["result"].values():
        pair = sym(value.get("altname", "").upper())
        if pair not in selected or not all(k in value for k in ("ordermin", "costmin", "lot_decimals")):
            continue
        rule = {k: value[k] for k in ("ordermin", "costmin", "lot_decimals")}
        if not (0 <= int(rule["lot_decimals"]) <= 16 and
                0 <= float(rule["ordermin"]) < 1e15 and 0 <= float(rule["costmin"]) < 1e15):
            raise ValueError("Bad rule "+pair)
        result[pair] = rule
    if BTC not in result:
        raise ValueError("Missing BTC trading limits")
    return result


def pack(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def capture(path=SOURCE):
    data, selected, stats = {}, set(), {}
    segments = {"full": ("2018-01-01", "2026-01-01"), **{k: v[:2] for k, v in QUARTERS.items()}}
    with requests.Session() as client:
        client.mount("https://", HTTPAdapter(max_retries=Retry(total=3, backoff_factor=1,
                                                              status_forcelist=(429, 500, 502, 503, 504))))
        for name, (lo, hi) in segments.items():
            print("Verifying", name, flush=True)
            with archive(client, name) as f:
                stats[name] = append_segment(f, midnight(lo), midnight(hi), data, selected)
        rules = limits(client, selected)
    written = {p: ts for p, ts in data.items() if ts}
    raw = pack(written)
    m = {"archives": HASHES, "segments": stats, "sha256": hashlib.sha256(raw).hexdigest(),
         "pairs": len(written), "ever_selected": sorted(selected),
         "rules_observed": datetime.now(timezone.utc).isoformat(), "rules": rules,
         "rules_sha256": hashlib.sha256(pack(rules)).hexdigest(),
         "no_observed_rule": sorted(selected-set(rules))}
    path.mkdir(exist_ok=True, parents=True)
    (path/"daily.json").write_bytes(raw)
    (path/"manifest.json").write_text(json.dumps(m, indent=2, sort_keys=True)+"\n")
    print("Final number of USD symbols", len(written), "selected", len(selected), flush=True)


def load(path):
    meta = json.loads((path/"manifest.json").read_text())
    raw = (path/"daily.json").read_bytes()
    if (hashlib.sha256(raw).hexdigest() != meta["sha256"] or HASHES != meta["archives"]
            or hashlib.sha256(pack(meta["rules"])).hexdigest() != meta["rules_sha256"]):
        raise ValueError("Source provenance mismatch")
    data = {p: {int(k): d for k, d in rows.items()} for p, rows in json.loads(raw).items()}
    if len(data) != meta["pairs"]:
        raise ValueError("Missing markets")
    return data, meta


if __name__ == "__main__":
    capture()
