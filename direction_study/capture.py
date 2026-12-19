"""Read only selected 15m members of Kraken's public multipart OHLCVT archive."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import tempfile
import zipfile
from bisect import bisect_right
from contextlib import contextmanager
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from entry_study.capture import PAIRS
from kraken_data import member_pair, normalize
from paper_trading import epoch, iso

START = int(epoch("2025-07-01T00:00:00Z"))
END = int(epoch("2026-01-01T00:00:00Z"))
INPUTS = Path("direction-inputs")
BASE = "https://assets.kraken.com/marketing/institutions/Kraken_OHLCVT_Full.zip.part"
URLS = tuple(BASE + f"{i:02}" for i in range(5))
FULL_SHA = "bc273e9027470b07d790a7fa4df9bb43f0dfc527c20c6ecae48402e123e7b1c7"


class NoRange(Exception):
    pass


def chunk(client, url, first, last):
    headers = {"Range": f"bytes={first}-{last}", "Accept-Encoding": "identity"}
    with client.get(url, headers=headers, stream=True, timeout=(15, 90)) as response:
        response.raise_for_status()
        if response.status_code != 206:
            raise NoRange("Server returned a full file")
        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
        if not match or tuple(map(int, match.groups()[:2])) != (first, last):
            raise NoRange("Inconsistent byte range")
        body = response.content
        if len(body) != last-first+1:
            raise IOError("Truncated archive segment")
        return body, int(match.group(3))


class JoinedArchive(io.RawIOBase):
    """Expose the five files as one seekable stream for zipfile with bounded reads."""
    def __init__(self, client, urls=URLS):
        self.client, self.urls = client, urls
        self.offset = 0
        self.boundaries = [0]
        for url in urls:
            size = chunk(client, url, 0, 0)[1]
            self.boundaries.append(self.boundaries[-1]+size)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.offset

    def seek(self, offset, whence=os.SEEK_SET):
        origin = {os.SEEK_SET: 0, os.SEEK_CUR: self.offset, os.SEEK_END: self.boundaries[-1]}
        value = origin[whence] + offset
        if value < 0:
            raise OSError("Negative seek")
        self.offset = value
        return value

    def readinto(self, buf):
        if not len(buf) or self.offset >= self.boundaries[-1]:
            return 0
        i = bisect_right(self.boundaries, self.offset)-1
        first = self.offset-self.boundaries[i]
        n = min(len(buf), self.boundaries[i+1]-self.offset)
        data, length = chunk(self.client, self.urls[i], first, first+n-1)
        if length != self.boundaries[i+1]-self.boundaries[i]:
            raise IOError("Archive changed during download")
        buf[:n] = data
        self.offset += n
        return n


@contextmanager
def whole_archive(client):
    with tempfile.TemporaryFile() as output:
        digest = hashlib.sha256()
        for url in URLS:
            with client.get(url, stream=True, timeout=(15, 120)) as r:
                r.raise_for_status()
                for b in r.iter_content(2**20):
                    digest.update(b)
                    output.write(b)
        if digest.hexdigest() != FULL_SHA:
            raise ValueError("Unexpected full archive hash")
        output.seek(0)
        yield output


def extract(stream):
    data, members = {}, {}
    with zipfile.ZipFile(stream) as archive:
        for info in archive.infolist():
            pair = member_pair(info.filename)
            if pair not in PAIRS or "__MACOSX" in info.filename:
                continue
            if pair in members or info.file_size > 100_000_000:
                raise ValueError(f"Unexpected member for {pair}")
            raw = archive.read(info)  # zipfile also checks CRC for each requested file
            rows = []
            for row in csv.reader(io.StringIO(raw.decode("utf-8-sig"))):
                if not row or row[0].lower() == "timestamp":
                    continue
                if START <= int(row[0]) < END:
                    rows.append(normalize(row, 5))
            members[pair] = {"member": info.filename, "sha256": hashlib.sha256(raw).hexdigest(),
                             "candles": len(rows)}
            if rows:
                data[pair] = rows
            print(pair, len(rows), flush=True)
    if set(members) != set(PAIRS):
        raise ValueError(f"Archive members missing: {sorted(set(PAIRS)-members.keys())}")
    return data, members


def capture(path=INPUTS):
    with requests.Session() as client:
        retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
        client.mount("https://", HTTPAdapter(max_retries=retry))
        mode = "http_ranges"
        try:
            with io.BufferedReader(JoinedArchive(client), buffer_size=1024**2) as stream:
                data, members = extract(stream)
        except NoRange as e:
            print(e, "Using official multi-part download", flush=True)
            mode = "full_sha256"
            with whole_archive(client) as stream:
                data, members = extract(stream)
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    manifest = {"start": iso(START), "end_exclusive": iso(END), "mode": mode, "sources": URLS,
                "members": members, "prices_sha256": hashlib.sha256(raw).hexdigest()}
    path.mkdir(exist_ok=True, parents=True)
    (path / "prices.json").write_bytes(raw)
    (path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    capture()
