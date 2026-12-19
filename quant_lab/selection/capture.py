"""Public Kraken archives. Pull 2017-18 USD and price histories quoted in EUR."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from paper_trading import DAY, STEP
from quant_lab.regimes.capture import HASHES, QUARTERS, archive, pack, read
from quant_lab.regimes.logic import WEEK, WINDOWS, midnight, panel
from quant_lab.selection.logic import EARLY

FOLDER = Path("selection-inputs")
MONDAYS = {ccy: {d for a,b in windows for d in range(midnight(a),midnight(b)+1,WEEK)}
           for ccy, windows in (("USD",[EARLY]), ("EUR",WINDOWS.values()))}


def symbol(p):
    return {"BTCEUR":"XBTEUR", "DOGEEUR":"XDGEUR", "BTCUSD":"XBTUSD", "DOGEUSD":"XDGUSD"}.get(p,p)


def catalog(z, currency):
    files = {15:{}, 1440:{}}
    for obj in z.infolist():
        m = re.fullmatch(r"([A-Z0-9]{1,18}"+currency+r")_(15|1440)\.CSV", Path(obj.filename).name.upper())
        if not m or "__MACOSX" in obj.filename:
            continue
        p, unit = symbol(m[1]), int(m[2])
        if obj.file_size > 120_000_000 or p in files[unit]:
            raise ValueError("Invalid archive entry "+p)
        files[unit][p] = obj
    if not all("XBT"+currency in rows for rows in files.values()):
        raise ValueError("Missing BTC history "+currency)
    return files


def openings(z, member, lower, upper, dates):
    with z.open(member) as f:
        last = None
        for line in csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig")):
            if not line or line[0].lower() == "timestamp":
                continue
            t = int(line[0])
            if not lower <= t < upper:
                continue
            if (last is not None and t <= last) or t%STEP:
                raise ValueError("Bad 15m sequence "+member.filename)
            last = t
            if t-t%DAY not in dates or not STEP <= t%DAY <= 4*STEP:
                continue
            price, vol = float(line[1]), float(line[5])
            if not vol:
                continue
            if not isfinite(price*vol) or price <= 0 or vol < 0:
                raise ValueError("Bad opening "+member.filename)
            yield t, price


def append(z, currency, lo, hi, data, selected):
    members = catalog(z,currency)
    for p,obj in sorted(members[1440].items()):
        market = data.setdefault(p,{})
        for d,px,vol in read(z,obj,lo,hi,DAY):
            if d in market:
                raise ValueError("Overlapping days")
            market[d] = {"close":px,"turnover":px*vol}
    dates = sorted(t for t in MONDAYS[currency] if lo <= t < hi)
    btc = data["XBT"+currency]
    if not dates or min(btc) > dates[0]-366*DAY or max(btc) < dates[-1]:
        raise ValueError("Insufficient reference coverage "+currency)
    # V3.1 liquidity function expects the suffix USD and a quote-volume field called usd.
    proxy = {p[:-3]+"USD":{t:{"close":v["close"],"usd":v["turnover"]} for t,v in values.items()}
             for p,values in data.items() if values}
    for t in dates:
        selected.update(p[:-3]+currency for p in panel(proxy,t))
    print(currency, len(members[1440]), "pairs", len(selected), "ever selected", flush=True)
    stats = Counter()
    for p in sorted(selected):
        if p not in members[15]:
            stats["missing_15m"] += 1
            continue
        for t,price in openings(z,members[15][p],lo,hi,MONDAYS[currency]):
            row = data[p].get(t-t%DAY)
            if row is not None and "fill" not in row:
                row["fill"] = [t, price]
                stats["available_openings"] += 1
    return dict(pairs=len(members[1440]), dates=len(dates), **stats)


def constraints(client, selected):
    r = client.get("https://api.kraken.com/0/public/AssetPairs", timeout=(10,40))
    r.raise_for_status()
    payload = r.json()
    if payload.get("error"):
        raise ValueError("Public pair metadata unavailable")
    rules = {}
    fields = ("ordermin", "costmin", "lot_decimals")
    for row in payload["result"].values():
        pair = symbol(row.get("altname", "").upper())
        if pair not in selected or not all(k in row for k in fields):
            continue
        rule = {k:row[k] for k in fields}
        if not (0 <= int(rule["lot_decimals"]) <= 16 and
                0 <= float(rule["ordermin"]) < 1.e15 and 0 <= float(rule["costmin"]) < 1.e15):
            raise ValueError("Bad minimum "+pair)
        rules[pair] = rule
    if not {"XBTUSD","XBTEUR"} <= set(rules):
        raise ValueError("Missing BTC limits")
    return rules


def capture(folder=FOLDER, frozen=None):
    markets, selected = {c:{} for c in MONDAYS}, {c:set() for c in MONDAYS}
    parts = {}
    with requests.Session() as client:
        client.mount("https://", HTTPAdapter(max_retries=Retry(total=4,backoff_factor=2,
                                                              status_forcelist=(429,500,502,503,504))))
        for name in HASHES:
            print("Verifying archive",name,flush=True)
            with archive(client,name) as stream, zipfile.ZipFile(stream) as z:
                if name == "full":
                    parts["usd_early"] = append(z,"USD",midnight("2016-01-01"),midnight("2019-01-01"),
                                                markets["USD"],selected["USD"])
                lo,hi = ("2018-01-01","2026-01-01") if name == "full" else QUARTERS[name][:2]
                parts["eur_"+name] = append(z,"EUR",midnight(lo),midnight(hi),markets["EUR"],selected["EUR"])
        names = selected["USD"] | selected["EUR"]
        rules = frozen["rules"] if frozen else constraints(client,names)
    series = {p:v for domain in markets.values() for p,v in domain.items() if v}
    raw = pack(series)
    meta = dict(archives=HASHES, segments=parts, sha256=hashlib.sha256(raw).hexdigest(),
                pairs=len(series), ever_selected=sorted(names), rules=rules,
                observed=frozen["observed"] if frozen else datetime.now(timezone.utc).isoformat(),
                rules_sha256=hashlib.sha256(pack(rules)).hexdigest(), no_rule=sorted(names-set(rules)))
    if frozen and frozen != meta:
        raise ValueError("New data differ from the frozen source")
    folder.mkdir(exist_ok=True, parents=True)
    (folder/"daily.json").write_bytes(raw)
    (folder/"manifest.json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")
    print("Fixed daily file",meta["sha256"],len(series),"markets",len(names),"selected",flush=True)


def load(folder=FOLDER):
    locked = json.loads(Path(__file__).with_name("locked.json").read_text())
    meta = json.loads((folder/"manifest.json").read_text())
    raw = (folder/"daily.json").read_bytes()
    if (meta != locked or HASHES != meta["archives"] or hashlib.sha256(raw).hexdigest() != meta["sha256"]
            or hashlib.sha256(pack(meta["rules"])).hexdigest() != meta["rules_sha256"]):
        raise ValueError("Input validation failed")
    data = {c:{} for c in MONDAYS}
    for p,series in json.loads(raw).items():
        for r in series.values():
            r["usd"] = r.pop("turnover")
        data[p[-3:]][p] = {int(t):r for t,r in series.items()}
    return data, meta


if __name__ == "__main__":
    capture()
