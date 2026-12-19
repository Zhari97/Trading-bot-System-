"""Re-use verified Kraken archive members. Preserve only the needed daily fields."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from direction_study.capture import JoinedArchive, NoRange, URLS, whole_archive
from kraken_data import member_pair, normalize
from paper_trading import DAY, STEP, epoch, iso

WARM = int(epoch("2021-01-01T00:00:00Z"))
START = int(epoch("2022-01-03T00:00:00Z"))
END = int(epoch("2025-06-30T00:00:00Z"))
INPUTS = Path("quant-inputs")
CHECKS = json.loads(Path(__file__).with_name("members.json").read_text())


def daily(rows):
    out, prev = {}, None
    for b in rows:
        t = b["ts"]
        if not WARM <= t < END+DAY or t % STEP or (prev is not None and t <= prev):
            raise ValueError("Off-grid, repeated or unsorted bar")
        prev = t
        if b["volume"] <= 0:
            continue
        d = t//DAY*DAY
        row = out.setdefault(d, {"usd": 0.0, "fill": None, "bars": 0})
        row["close"] = b["close"]
        row["last"] = t
        row["bars"] += 1
        row["usd"] += b["close"]*b["volume"]
        if row["fill"] is None and STEP <= t-d <= 4*STEP:
            row["fill"] = [t, b["open"]]
    return out


def extract(stream):
    data = {}
    with zipfile.ZipFile(stream) as z:
        for info in z.infolist():
            p = member_pair(info.filename)
            if p not in CHECKS or "__MACOSX" in info.filename:
                continue
            if p in data or info.file_size > 100_000_000:
                raise ValueError("Unexpected archive member")
            raw = z.read(info)
            if hashlib.sha256(raw).hexdigest() != CHECKS[p]:
                raise ValueError(f"Original member changed for {p}")
            rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
            bars = (normalize(r, 5) for r in rows if r and r[0].lower() != "timestamp"
                    and WARM <= int(r[0]) < END+DAY)
            data[p] = daily(bars)
            print(p, len(data[p]), "days", flush=True)
    if set(data) != set(CHECKS):
        raise ValueError("Missing archive members")
    return data


def capture(path=INPUTS):
    with requests.Session() as client:
        retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
        client.mount("https://", HTTPAdapter(max_retries=retry))
        mode = "ranges"
        try:
            with io.BufferedReader(JoinedArchive(client, URLS), buffer_size=1024**2) as stream:
                data = extract(stream)
        except NoRange:
            mode = "full"
            with whole_archive(client) as stream:
                data = extract(stream)
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    manifest = {"warmup": iso(WARM), "start": iso(START), "liquidation": iso(END),
                "sources": URLS, "members": CHECKS, "mode": mode,
                "days": {p: len(v) for p, v in data.items()}, "sha256": hashlib.sha256(raw).hexdigest()}
    path.mkdir(exist_ok=True, parents=True)
    (path/"daily.json").write_bytes(raw)
    (path/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


def load(path):
    manifest = json.loads((path/"manifest.json").read_text())
    raw = (path/"daily.json").read_bytes()
    if (manifest["members"] != CHECKS or hashlib.sha256(raw).hexdigest() != manifest["sha256"]
            or manifest["start"] != iso(START) or manifest["liquidation"] != iso(END)):
        raise ValueError("Unexpected input")
    data = {p: {int(k): d for k, d in rows.items()} for p, rows in json.loads(raw).items()}
    if set(data) != set(CHECKS) or {p: len(rows) for p, rows in data.items()} != manifest["days"]:
        raise ValueError("Unexpected days")
    return data, manifest


if __name__ == "__main__":
    capture()
