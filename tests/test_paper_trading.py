import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from audit_ledger import append_event
from outcome_tracker import evaluate_signal, fetch_ohlc, journal_artifacts
from paper_trading import (DAY, DEFAULTS, STEP, account, closed_window, epoch, iso,
                           read_events, reconcile, resolve_plan)
from signal_history import build_signal_record

T = int(epoch("2030-01-02T12:00:00+00:00"))


def signal(side="LONG", pair="BTCUSD", at=T):
    return {"timestamp_utc": iso(at - 43), "signal_candle_utc": iso(at - STEP * 2),
            "paper_eligible": True, "level": "FORTE", "direction": side,
            "price": 100, "pair": pair, "trade_plan": {
                "entry": 100, "entry_zone_low": 99.75, "entry_zone_high": 100.25,
                "stop_loss": 99 if side == "LONG" else 101,
                "take_profit": 105 if side == "LONG" else 95}}


def bar(index, low=99.5, high=100.5, opened=100, close=100):
    return dict(ts=T + index * STEP, open=opened, low=low, high=high, close=close)


def clock(n):
    return datetime.fromtimestamp(T + n * STEP, timezone.utc)


def result(bars, side="LONG", n=4):
    s = signal(side)
    return resolve_plan(s, *closed_window(s["timestamp_utc"], bars, clock(n)))


class PaperTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "events.jsonl"
        append_event("PAPER_START", DEFAULTS, path=self.path)

    def test_long_stop_first_even_if_target_later(self):
        o = evaluate_signal(signal(), [bar(1, high=111), bar(0, low=98)], clock(2))
        r = o["trade_plan_outcome"]
        self.assertEqual((r["status"], r["sl_hit"], r["tp_hit"]), ("SL", True, False))
        self.assertEqual(r["exit_at"], iso(T + STEP))

    def test_short_target_first(self):
        self.assertEqual(result([bar(0, low=94), bar(1, high=103)], "SHORT")["status"], "TP")

    def test_gaps_and_same_candle(self):
        self.assertEqual(result([bar(0, low=98, high=106)])["status"], "AMBIGUOUS")
        self.assertEqual(result([bar(0), bar(1, low=96, high=106, opened=97)])["exit"], 97)
        self.assertEqual(result([bar(1, low=98)])["status"], "DATA_GAP")
        self.assertEqual(result([bar(0), bar(2, high=106)])["status"], "DATA_GAP")
        self.assertEqual(result([bar(0, low=97, opened=98)])["status"], "NO_FILL")
        self.assertEqual(result([bar(0, high=float('nan'))])["status"], "DATA_GAP")

    def test_do_not_use_partial_candles(self):
        self.assertEqual(result([bar(-1, low=90), bar(0, high=109)], n=0)["status"], "PENDING")
        self.assertEqual(result([bar(-1, low=90), bar(0), bar(1, high=109)], n=1)["status"], "OPEN")
        r = result([bar(0, high=105, opened=100.1)])
        self.assertAlmostEqual(r["gross_pct"], 100 * 4.9 / 100.1)

    def test_timeout_and_horizon_boundary(self):
        bars = [bar(i) for i in range(DAY // STEP)] + [bar(96, high=107)]
        o = evaluate_signal(signal(), bars, clock(97))
        self.assertEqual(o["trade_plan_outcome"]["status"], "TIMEOUT")
        self.assertEqual(o["outcomes"]["24h"]["status"], "READY")
        o = evaluate_signal(signal(), bars[2:], clock(97))
        self.assertEqual(o["outcomes"]["1h"]["status"], "INCOMPLETE")

    def test_recovery_idempotent_and_excludes_blocked_or_old(self):
        s = signal()
        other = [dict(s, pair="A", paper_eligible=False), dict(s, pair="B", level="SETUP"),
                 dict(s, pair="C", timestamp_utc=iso(0))]
        cache = reconcile(self.path, other + [s, dict(s, timestamp_utc=iso(T - 23))],
                          lambda p: [bar(0)], clock(1))
        self.assertEqual(cache["counts"], {"OPEN": 1})
        r = reconcile(self.path, [], lambda p: [bar(0), bar(1, high=106)], clock(2))
        self.assertAlmostEqual(r["balance_eur"], 1002.05)
        self.assertAlmostEqual(r["costs_eur"], 0.45)
        self.assertIsNone(r["profit_factor"])
        again = reconcile(self.path, [s], lambda p: self.fail(), clock(3))
        self.assertEqual(again, r)
        self.assertEqual(len(read_events(self.path)), 3)

    def test_missing_data_retries_and_ambiguity_is_not_a_win(self):
        r = reconcile(self.path, [signal()], lambda p: [], clock(3))
        self.assertEqual(r["counts"], {"DATA_GAP": 1})
        r = reconcile(self.path, [], lambda p: [bar(0, low=98, high=107)], clock(3))
        self.assertEqual(r["counts"], {"AMBIGUOUS": 1})
        self.assertEqual(r["closed"], 0)
        self.assertIsNone(r["win_rate_pct"])
        self.assertEqual(r["balance_eur"], 1000)

    def test_overlap_net_pnl_drawdown_and_profit_factor(self):
        a = dict(pair="A", timestamp_utc=iso(T-10), entry_at=iso(T), exit_at=iso(T+2*STEP),
                 gross_pct=5, status="TP")
        b = dict(a, pair="B", exit_at=iso(T+3*STEP), gross_pct=-1, status="SL")
        c = dict(a, timestamp_utc=iso(T+10), entry_at=iso(T+STEP))
        r = account([c, b, a], DEFAULTS, iso(T))
        self.assertEqual(r["counts"], {"TP": 1, "SL": 1, "SKIPPED": 1})
        self.assertAlmostEqual(r["balance_eur"], 1001.1)
        self.assertEqual(r["win_rate_pct"], 50)
        self.assertAlmostEqual(r["profit_factor"], 2.05 / .95)
        self.assertAlmostEqual(r["max_drawdown_pct"], 95 / 1002.05)

    def test_fee_can_turn_a_small_gain_into_a_loss(self):
        r = reconcile(self.path, [signal()], lambda p: [bar(i, close=100.4) for i in range(96)], clock(96))
        self.assertEqual(r["win_rate_pct"], 0)
        self.assertAlmostEqual(r["net_eur"], -.25)

    def test_ledger_corruption_is_not_a_balance_reset(self):
        self.path.write_text(self.path.read_text().replace("1000.0", "999.0"))
        with self.assertRaises(ValueError):
            reconcile(self.path, [], None, clock(1))

    def test_journal_requires_explicit_approval(self):
        self.assertFalse(build_signal_record("ETHUSD", {})["paper_eligible"])
        self.assertTrue(build_signal_record("ETHUSD", {"paper_eligible": True})["paper_eligible"])

    @patch("outcome_tracker._github_get")
    def test_listing_pagination_and_origin(self, get):
        item = {"id": 12, "created_at": iso(T), "expired": False, "name": "live-signal-journal-1",
                "workflow_run": {"head_repository_id": 1, "repository_id": 1, "head_branch": "main"}}
        other = dict(item, name="dashboard-state")
        get.side_effect = [{"artifacts": [other] * 100}, {"artifacts": [item, item,
                           dict(item, id=22, workflow_run={"head_branch": "dev"})]}]
        self.assertEqual(list(journal_artifacts(clock(-1))), [item])

    @patch("outcome_tracker.requests.get")
    def test_public_feed_uses_no_github_headers(self, get):
        get.return_value.json.return_value = {"result":{"X":[[T,100,101,99,100]]}}
        self.assertEqual(fetch_ohlc("X", 15)[0]["open"], 100)
        self.assertNotIn("headers", get.call_args.kwargs)

    def test_tracker_bootstrap_and_new_plan(self):
        import json
        import outcome_tracker as tracker
        dest = self.path.parent / "output"
        old = {"events.jsonl": self.path.read_bytes(),
               "summary.json": json.dumps({"evaluated_at_utc": iso(T)}).encode()}
        with patch.multiple(tracker, PAPER_BRANCH="paper-history", OUT_DIR=dest,
                            OUT_SUMMARY=dest / "summary.json", OUT_JSONL=dest / "signal_outcomes.jsonl"), \
                patch.object(tracker, "archive_file", side_effect=old.__getitem__), \
                patch.object(tracker, "collect_signal_records", return_value=[signal()]), \
                patch.object(tracker, "fetch_ohlc", return_value=[bar(0, high=110)]), \
                patch.object(tracker.time, "sleep"), patch.object(tracker, "datetime", wraps=datetime) as dt:
            dt.now.return_value = clock(1)
            tracker.main()
        summary = json.loads((dest / "summary.json").read_text())
        self.assertAlmostEqual(summary["paper"]["balance_eur"], 1002.05)
        self.assertEqual(len(read_events(dest / "events.jsonl")), 3)
