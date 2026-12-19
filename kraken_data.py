"""Public Kraken 15m inputs for offline replay. Never load exchange credentials."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

from paper_trading import STEP

ROOT = Path("replay-inputs")
# Fixed period, specified before inspecting performance. Never silently move a holdout.
QUARTERS = ("2026Q2", "2026Q3")
BASE = "https://assets.kraken.com/marketing/institutions/Kraken_OHLCVT_"
REST = "https://api.kraken.com/0/public/OHLC"


def normalize(row, volume_index):
    candle = {"ts": int(row[0]), "open": float(row[1]), "high": float(row[2]),
              "low": float(row[3]), "close": float(row[4]), "volume": float(row[volume_index])}
    px = [candle[k] for k in ("open", "high", "low", "close")]
    if (candle["ts"] % STEP or not all(math.isfinite(x) and x > 0 for x in px)
            or not math.isfinite(candle["volume"]) or candle["volume"] < 0
            or max(px) != candle["high"] or min(px) != candle["low"]):
        raise ValueError(f"Bad candle at {row[0]}")
    return candle


def member_pair(name):
    name = Path(name).name.upper().replace("BTCUSD", "XBTUSD").replace("DOGEUSD", "XDGUSD")
    match = re.fullmatch(r"([A-Z0-9]+USD)_15\.CSV", name)
    return match.group(1) if match else None


def read_quarter(path, pairs):
    result = {}
    with zipfile.ZipFile(path) as z:
        for member in z.infolist():
            pair = member_pair(member.filename)
            if pair not in pairs:
                continue
            if pair in result or member.file_size > 16_000_000:
                raise ValueError(f"Unexpected archive member for {pair}")
            with z.open(member) as f:
                rows = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig"))
                result[pair] = [normalize(r, 5) for r in rows if r and r[0].lower() != "timestamp"]
    return result


def quarter_data(quarter, pairs):
    if not re.fullmatch(r"20[0-9]{2}Q[1-4]", quarter):
        raise ValueError(quarter)
    digest = hashlib.sha256()
    with tempfile.TemporaryFile() as f, requests.get(BASE + quarter + ".zip", stream=True,
                                                      timeout=(10, 90)) as response:
        response.raise_for_status()
        for block in response.iter_content(chunk_size=1024**2):
            f.write(block)
            digest.update(block)
        return read_quarter(f, pairs), digest.hexdigest()


def recent(pair, cutoff):
    response = requests.get(REST, params={"pair": pair, "interval": 15}, timeout=25)
    response.raise_for_status()
    payload = response.json()
    if payload.get("error"):
        raise ValueError(payload["error"])
    result = payload["result"]
    key, = [name for name in result if name != "last"]
    # The final provider row can still be forming. Use a single cutoff across all pairs.
    rows = result[key][:-1]
    return [normalize(r, 6) for r in rows if int(r[0]) + STEP <= cutoff]


def capture(root=ROOT):
    journal = [json.loads(line) for line in (root / "signal_outcomes.jsonl").read_text().splitlines()]
    pairs = sorted({r["pair"] for r in journal if r.get("signal_candle_utc")})
    if not pairs or len(pairs) > 40 or not all(re.fullmatch(r"[A-Z0-9]+USD", p) for p in pairs):
        raise ValueError("Invalid pair list in tracker output")
    cutoff = int(datetime.now(timezone.utc).timestamp()) // STEP * STEP
    manifest = {"pairs": pairs, "cutoff": cutoff, "quarter_sha256": {}, "unavailable": []}
    latest = {}
    for pair in pairs:
        for attempt in range(3):
            try:
                latest[pair] = recent(pair, cutoff)
                break
            except (requests.RequestException, ValueError):
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        time.sleep(1)
    print("Kraken recent", {p: len(v) for p, v in latest.items()}, flush=True)
    (root / "recent.json").write_text(json.dumps(latest, separators=(",", ":"), allow_nan=False))
    archive = {p: [] for p in pairs}
    for quarter in QUARTERS:
        try:
            values, digest = quarter_data(quarter, pairs)
        except (requests.RequestException, zipfile.BadZipFile) as exc:
            print(f"::warning::Kraken {quarter} missing: {exc}")
            manifest["unavailable"].append(quarter)
            continue
        manifest["quarter_sha256"][quarter] = digest
        missing = [pair for pair in pairs if not values.get(pair)]
        if missing:
            manifest["unavailable"].append({"quarter": quarter, "pairs": missing})
        for p, bars in values.items():
            archive[p].extend(bars)
        print(quarter, {p: len(v) for p, v in values.items()}, flush=True)
    (root / "quarters.json").write_text(json.dumps(archive, separators=(",", ":"), allow_nan=False))
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    capture()
