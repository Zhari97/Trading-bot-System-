import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import crypto_universe_cache as cache
import market_universe as market


class TestUniverseCache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "crypto_universe.json"
        self.pairs = market.DEFAULT_CRYPTO_PAIRS + ["XMRUSD", "XRPUSD"]
        for p in (patch.object(cache, "CACHE_PATH", self.path),
                  patch.object(cache, "DYNAMIC_CRYPTO_UNIVERSE", True),
                  patch.object(market, "DYNAMIC_CRYPTO_UNIVERSE", True)):
            p.start()
            self.addCleanup(p.stop)

    def test_rate_limit_is_not_saved_and_next_scan_recovers(self):
        with patch.object(market, "_fetch_top_crypto_symbols", side_effect=RuntimeError("429")):
            self.assertEqual(cache.get_cached_crypto_pairs(5), market.DEFAULT_CRYPTO_PAIRS)
        self.assertFalse(self.path.exists())
        with patch.object(cache, "discover_crypto_pairs", return_value=self.pairs) as lookup:
            self.assertEqual(cache.get_cached_crypto_pairs(5), self.pairs)
            self.assertEqual(cache.get_cached_crypto_pairs(5), self.pairs)
            self.assertEqual(lookup.call_count, 1)
        self.assertEqual(json.loads(self.path.read_text())["pairs"], self.pairs)

    def test_expired_list_is_not_refreshed_by_an_error(self):
        self.path.write_text(json.dumps(dict(created_at=1, pairs=self.pairs)))
        before = self.path.read_bytes()
        with patch.object(cache, "discover_crypto_pairs", return_value=[]):
            self.assertEqual(cache.get_cached_crypto_pairs(5), market.DEFAULT_CRYPTO_PAIRS)
        self.assertEqual(before, self.path.read_bytes())

    def test_legacy_reduced_cache_and_partial_ranking_are_retried(self):
        cache._write_cache(market.DEFAULT_CRYPTO_PAIRS)
        with patch.object(cache, "discover_crypto_pairs", side_effect=[self.pairs[:4], self.pairs]) as lookup:
            self.assertEqual(cache.get_cached_crypto_pairs(5), self.pairs[:4])
            self.assertEqual(cache.get_cached_crypto_pairs(5), self.pairs)
            self.assertEqual(lookup.call_count, 2)

    def test_fixed_mode_bypasses_ranking_and_preserves_static_list(self):
        cache._write_cache(self.pairs)
        with patch.object(cache, "DYNAMIC_CRYPTO_UNIVERSE", False), patch.object(cache, "discover_crypto_pairs") as lookup:
            self.assertEqual(cache.get_cached_crypto_pairs(5), market.DEFAULT_CRYPTO_PAIRS)
            lookup.assert_not_called()
