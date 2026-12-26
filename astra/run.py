"""Un ciclo di raccolta: python -m astra.run  (oppure --loop per ripeterlo)."""
from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

from astra import news, prices
from astra.reactions import HORIZONS, reaction

log = logging.getLogger("astra")
LOOP_SECONDS = 300
MAX_NEWS_DELAY = 3600      # piu' vecchie al primo avvistamento: non si misura
GIVE_UP_AFTER = 48 * 3600  # oltre, la reazione resta mancante


def _read(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            log.warning("riga illeggibile ignorata in %s", path.name)
    return rows


def _append(path, rows):
    broken = path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with path.open("a", encoding="utf-8") as handle:
        if broken and rows:
            handle.write("\n")
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def cycle(root: Path, now: int, price_sources=None, feeds=None, fetch_feed=news.fetch):
    price_sources = prices.SOURCES if price_sources is None else price_sources
    feeds = news.FEEDS if feeds is None else feeds
    root.mkdir(parents=True, exist_ok=True)
    errors, markets, candles = [], {}, {}
    for asset in prices.ASSETS:
        data = {}
        for name, fetcher in price_sources.items():
            try:
                data[name] = fetcher(asset)
            except Exception as exc:  # una fonte guasta non ferma le altre
                errors.append(f"{name} {asset}: {type(exc).__name__}")
        candles[asset], status = prices.consensus(data, now)
        last = candles[asset][-1] if candles[asset] else None
        markets[asset] = {"status": status, "last": last}

    news_file, reaction_file = root / "news.jsonl", root / "reactions.jsonl"
    known = _read(news_file)
    links = {item["link"] for item in known}
    new = []
    for source, url in feeds.items():
        try:
            for item in fetch_feed(source, url, now):
                if item["link"] not in links:
                    links.add(item["link"])
                    new.append(item)
        except Exception as exc:
            errors.append(f"{source}: {type(exc).__name__}")
    _append(news_file, new)

    done = {(r["link"], r["asset"], r["horizon"]) for r in _read(reaction_file)}
    found = []
    for item in known + new:
        published = item["published_at"]
        if (published is None or not 0 <= item["seen_at"] - published <= MAX_NEWS_DELAY
                or now - published > GIVE_UP_AFTER):
            continue
        # Senza asset nel titolo la notizia si confronta con tutti.
        for asset in item["assets"] or prices.ASSETS:
            for horizon in HORIZONS:
                if (item["link"], asset, horizon) in done:
                    continue
                result = reaction(candles[asset], published, horizon)
                if result:
                    found.append({"link": item["link"], "title": item["title"],
                                  "asset": asset, "published_at": published,
                                  "delay_seconds": item["seen_at"] - published, **result})
    _append(reaction_file, found)

    status = {"heartbeat": now, "markets": markets, "errors": errors,
              "new_news": len(new), "new_reactions": len(found), "real_orders": False}
    temporary = root / "status.tmp"
    temporary.write_text(json.dumps(status, indent=2), encoding="utf-8")
    temporary.replace(root / "status.json")
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/astra"))
    parser.add_argument("--loop", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            status = cycle(args.root, int(time.time()))
        except Exception:
            if not args.loop:
                raise
            log.exception("ciclo fallito, riprovo al prossimo")
        else:
            log.info("mercati=%s notizie=%s reazioni=%s errori=%s",
                     {a: m["status"] for a, m in status["markets"].items()},
                     status["new_news"], status["new_reactions"], status["errors"])
        if not args.loop:
            return 0 if any(m["status"] == "OK" for m in status["markets"].values()) else 1
        time.sleep(LOOP_SECONDS - time.time() % LOOP_SECONDS + 20)

if __name__ == "__main__":
    raise SystemExit(main())
