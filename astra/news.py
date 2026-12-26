"""Notizie da feed RSS/Atom. Le notizie non generano mai ordini."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

FEEDS = {
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    "BCE": "https://www.ecb.europa.eu/rss/press.html",
    "SEC": "https://www.sec.gov/news/pressreleases.rss",
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
}
ASSET_WORDS = {"BTC": r"bitcoin|btc", "ETH": r"ethereum|ether|eth",
               "SOL": r"solana", "XRP": r"xrp|ripple"}
TOPICS = {
    "tassi": r"interest rate|rate (cut|hike|decision)|fomc|monetary policy",
    "inflazione": r"inflation|cpi|consumer price",
    "lavoro": r"payrolls?|unemployment|jobless|labou?r market",
    "regolamentazione": r"sec|regulat\w*|lawsuit|enforcement",
    "etf": r"etfs?|institutional (flows?|inflows?|outflows?)",
    "geopolitica": r"war|sanctions?|tariffs?|geopolit\w*",
}


def _match(patterns, text):
    return [name for name, p in patterns.items() if re.search(rf"\b(?:{p})\b", text, re.I)]


def _time(value):
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        return None  # senza fuso orario non si puo' allineare al mercato
    return int(parsed.astimezone(timezone.utc).timestamp())


def parse_feed(content: bytes, source: str, seen_at: int):
    if b"<!DOCTYPE" in content or b"<!ENTITY" in content:
        raise ValueError("feed con DTD non accettato")
    items = []
    for node in ET.fromstring(content).iter():
        if node.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        fields = {}
        for child in node:
            name = child.tag.rsplit("}", 1)[-1]
            text = (child.text or "").strip() or child.get("href", "")
            fields.setdefault(name, text)
        title = html.unescape(fields.get("title", ""))
        link = fields.get("link", "")
        published = _time(fields.get("pubDate") or fields.get("published")
                          or fields.get("updated") or fields.get("date"))
        if not title or not link.startswith("http"):
            continue
        items.append({"title": title[:300], "source": source, "link": link,
                      "published_at": published, "seen_at": seen_at,
                      "assets": _match(ASSET_WORDS, title), "topics": _match(TOPICS, title)})
    return items


def fetch(source, url, seen_at):
    response = requests.get(url, timeout=15, headers={"User-Agent": "astra-research/0.1"})
    response.raise_for_status()
    return parse_feed(response.content, source, seen_at)
