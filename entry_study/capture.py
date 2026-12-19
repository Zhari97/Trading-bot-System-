"""Download one public archive. No access to orders, private exchange or Telegram APIs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from kraken_data import BASE, quarter_data

QUARTER = "2026Q1"
PAIRS = ("BNBUSD", "ETHUSD", "HYPEUSD", "SOLUSD", "TRXUSD", "XBTUSD", "XDGUSD",
         "XMRUSD", "XRPUSD", "ZECUSD")
INPUTS = Path("entry-inputs")


def capture(path=INPUTS):
    data, digest = quarter_data(QUARTER, PAIRS)
    missing = [pair for pair in PAIRS if not data.get(pair)]
    if missing:
        raise ValueError(f"Missing markets: {missing}")
    path.mkdir(exist_ok=True, parents=True)
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    manifest = {"quarter": QUARTER, "url": BASE + QUARTER + ".zip", "archive_sha256": digest,
                "prices_sha256": hashlib.sha256(raw).hexdigest(),
                "bar_counts": {p: len(data[p]) for p in PAIRS}}
    (path / "prices.json").write_bytes(raw)
    (path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(manifest)


if __name__ == "__main__":
    capture()
