import json
import tempfile
import unittest
from pathlib import Path

from astra import news, prices
from astra.reactions import reaction
from astra.run import cycle

NOW = 1_800_000_000 // 900 * 900


def bars(price=100.0, n=200, end=NOW):
    return [{"ts": end - (n - i) * 900, "open": price, "high": price, "low": price,
             "close": price, "volume": 1.0} for i in range(n)]


class PriceTests(unittest.TestCase):
    def test_outlier_is_excluded(self):
        got, status = prices.consensus({"a": bars(), "b": bars(100.1), "c": bars(110)}, NOW)
        self.assertEqual((status, got[-1]["excluded"]), ("OK", ["c"]))

    def test_one_source_or_disagreement_suspends(self):
        self.assertEqual(prices.consensus({"a": bars()}, NOW)[1], "SOSPESA")
        self.assertEqual(prices.consensus({"a": bars(), "b": bars(103)}, NOW)[1], "SOSPESA")
        self.assertEqual(prices.consensus({}, NOW)[1], "SOSPESA")

    def test_forming_and_stale_candles(self):
        forming = bars(end=NOW + 900)
        self.assertEqual(prices.consensus({"a": forming, "b": forming}, NOW)[0][-1]["ts"], NOW - 900)
        old = bars(end=NOW - 900)
        self.assertEqual(prices.consensus({"a": old, "b": old}, NOW)[1], "SOSPESA")

    def test_column_order(self):
        self.assertEqual(prices.parse_coinbase([[900, 1, 4, 2, 3, 5]])[0],
                         prices.parse_binance([[900000, "2", "4", "1", "3", "5"]])[0])


class NewsTests(unittest.TestCase):
    RSS = (b"<rss><channel><item><title>Bitcoin ETF update</title><link>https://x.test/1</link>"
           b"<pubDate>Fri, 15 Jan 2027 07:00:00 GMT</pubDate></item></channel></rss>")

    def test_parse_and_tags(self):
        item, = news.parse_feed(self.RSS, "test", NOW)
        self.assertEqual((item["assets"], item["topics"]), (["BTC"], ["etf"]))
        with self.assertRaises(ValueError):
            news.parse_feed(b"<!DOCTYPE x><rss/>", "test", NOW)

    def test_reaction_waits_and_uses_prior_price(self):
        published = NOW - 4000
        candles = bars()
        for c in candles:
            if c["ts"] + 900 > published:
                c["close"] = 102.0
        self.assertEqual(reaction(candles, published, "1h")["return_pct"], 2.0)
        self.assertIsNone(reaction(candles, published, "4h"))

    def test_cycle_does_not_duplicate(self):
        item = {"title": "Bitcoin", "link": "https://x.test/1", "published_at": NOW - 4000,
                "seen_at": NOW - 3900, "assets": ["BTC"], "topics": []}
        src = {"a": lambda asset: bars(), "b": lambda asset: bars()}

        def broken(asset):
            raise OSError

        src["c"] = broken
        with tempfile.TemporaryDirectory() as tmp:
            run = lambda: cycle(Path(tmp), NOW, src, {"t": "u"}, lambda *a: [item])
            first, second = run(), run()
            self.assertEqual((first["new_reactions"], second["new_reactions"]), (2, 0))
            self.assertEqual(len(first["errors"]), 4)
            self.assertFalse(json.loads((Path(tmp) / "status.json").read_text())["real_orders"])

    def test_truncated_line_does_not_stop_the_cycle(self):
        src = {"a": lambda asset: bars(), "b": lambda asset: bars()}
        item = {"title": "x", "link": "https://x.test/2", "published_at": NOW - 4000,
                "seen_at": NOW - 3900, "assets": ["BTC"], "topics": []}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "news.jsonl").write_text('{"link": "tronc')
            cycle(Path(tmp), NOW, src, {"t": "u"}, lambda *a: [item])
            self.assertEqual(cycle(Path(tmp), NOW, src, {"t": "u"}, lambda *a: [item])["new_news"], 0)


if __name__ == "__main__":
    unittest.main()
