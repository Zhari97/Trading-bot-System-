"""Integration contracts between the operational signal runner and the historical account."""
import json
import random
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from audit_ledger import append_event
from kraken_backtest import LOOKBACK, START, Timeline, compare_live, simulate, stopped_paths
from kraken_data import member_pair, normalize, recent
from paper_trading import DAY, DEFAULTS, STEP, iso, read_events, reconcile
from signal_quality_guard import analizza_coppia_con_guard, applica_filtro_rsi
from trade_plan import costruisci_trade_plan


def series(n=900):
    rng = random.Random(42)
    bars = []
    px = 100.0
    for i in range(n):
        close = px + rng.uniform(-0.6, 0.6)
        bars.append(dict(ts=START+i*STEP, open=px, high=max(px, close)+0.05,
                         low=min(px, close)-0.05, close=close, volume=100.))
        px = close
    return bars


def clock(t):
    return datetime.fromtimestamp(t, timezone.utc)


def bar(t, o=100, low=99.5, high=100.5):
    return dict(ts=t, open=o, high=high, low=low, close=100, volume=100)


def plan(t):
    return dict(timestamp_utc=iso(t + STEP + 1), signal_candle_utc=iso(t), pair="ETHUSD",
                level="FORTE", paper_eligible=True, direction="LONG", price=100, trade_plan={
                    "entry": 100, "entry_zone_low": 99.75, "entry_zone_high": 100.25,
                    "stop_loss": 99, "take_profit": 105})


class TestKrakenReplay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "events.jsonl"
        with patch("audit_ledger.datetime") as dt:
            dt.now.return_value = clock(START)
            append_event("PAPER_START", DEFAULTS, path=self.path)

    def test_archive_symbols_and_price_validation(self):
        self.assertEqual(member_pair("q/BTCUSD_15.csv"), "XBTUSD")
        self.assertEqual(member_pair("DOGEUSD_15.csv"), "XDGUSD")
        self.assertIsNone(member_pair("ETHUSD_5.csv"))
        for raw in ([START, 1, 2, 0.9, 3, 5], [START+1, 1, 1, 1, 1, 5],
                    [START, 1, 1, 1, 1, "nan"]):
            with self.assertRaises(ValueError):
                normalize(raw, 5)

    def test_rest_drops_forming_row_and_uses_common_cutoff(self):
        rows = [[START+i*STEP, 1, 1, 1, 1, 0, 5] for i in range(3)]
        with patch("kraken_data.requests.get") as request:
            request.return_value.json.return_value = {"result": {"last": 0, "XETHZUSD": rows}}
            self.assertEqual(len(recent("ETHUSD", START+3*STEP)), 2)
            self.assertEqual(len(recent("ETHUSD", START+STEP)), 1)

    def test_trailing_context_matches_production_and_ignores_future(self):
        bars = series()
        market = Timeline(bars)
        for i in (719, 745, 782, 810):
            prefix = bars[i+1-LOOKBACK:i+1]
            hostile = bar(bars[i+1]["ts"], low=0.1, high=1e6)
            with patch("signal_engine.scarica_candele_ohlc", return_value=prefix + [hostile]):
                live = analizza_coppia_con_guard("ETHUSD")
            emitted = iso(hostile["ts"] + 1)
            replay = market.signal("ETHUSD", i, emitted)
            self.assertEqual(replay, Timeline(prefix).signal("ETHUSD", LOOKBACK-1, emitted))
            self.assertEqual(replay["trade_plan"], costruisci_trade_plan(live))
            self.assertEqual(replay["direction"], live["classificazione"]["direzione"])
            self.assertEqual(replay["level"], live["classificazione"]["livello"])
            self.assertEqual(replay["score"], live["score"])
            self.assertEqual(replay["confluence"], live["confluenza"])
            self.assertEqual(replay["price"], live["prezzo"])
            window = market.ctx.closed_window(i+1, LOOKBACK)
            for name in ("ema50", "rsi14", "macd_istogramma", "atr14", "bb_centro", "senkou_b"):
                self.assertEqual(getattr(window, name)[-1], getattr(live["ctx"], name)[-2])
            if i == 745:
                self.assertTrue(replay["paper_eligible"])
                previous = dict(direction=replay["direction"], score=replay["score"])
                self.assertFalse(market.signal("ETHUSD", i, emitted, previous)["paper_eligible"])

    def test_reject_forming_duplicate_offgrid_and_short_history_after_gap(self):
        bars = series(100)
        with self.assertRaises(ValueError):
            Timeline(bars).signal("ETHUSD", 99, iso(bars[-1]["ts"]+STEP-1))
        for bad in (bars + [bars[-1]], bars[::-1], [bar(START+1)]):
            with self.assertRaises(ValueError):
                Timeline(bad)
        with self.assertRaises(ValueError):
            Timeline(bars[:90]+bars[91:]).signal("ETHUSD", 98, iso(START+100*STEP))

    def test_rsi_filter_precedes_planning_on_both_sides(self):
        for side, rsi in (("LONG", 80), ("SHORT", 20)):
            c = dict(livello="FORTE", direzione=side, alert_automatico=True)
            data = dict(classificazione=c, ctx=SimpleNamespace(rsi14=[rsi], i=0))
            self.assertIsNone(costruisci_trade_plan(applica_filtro_rsi(data)))
            self.assertFalse(c["alert_automatico"])
            self.assertEqual(c["livello"], "SETUP")

    def test_next_full_open_and_intrabar_ambiguity(self):
        a = START + 2*STEP
        for opening, status in ((100.4, "NO_FILL"), (100, "AMBIGUOUS")):
            market = Timeline([bar(a-STEP, high=109), bar(a, opening, low=98, high=107)])
            result = market.outcome(plan(START), clock(a+STEP))
            self.assertEqual((result["entry_at"], result["status"]), (iso(a), status))
            self.assertNotIn("gross_pct", result)

    def test_timeout_exactly_at_end_with_censoring_after_cutoff(self):
        a = START + 2*STEP
        bars = [bar(a+j*STEP) for j in range(96)]
        report = simulate([plan(START), plan(START+STEP)], {"ETHUSD": Timeline(bars)},
                          DEFAULTS, START, a+DAY)
        self.assertEqual(report["counts"], {"TIMEOUT": 1})
        self.assertAlmostEqual(report["balance_eur"], 999.55)
        self.assertEqual(report["attribution"]["all"]["weighted_gross_pct"], 0)
        self.assertEqual([x["net_eur"] for x in report["cost_scenarios"]], [0, -0.225, -0.45])
        self.assertEqual(DEFAULTS["costs"]["entry_fee_pct"], 0.4)

    def test_follow_up_never_uses_stop_candle_or_extends_deadline(self):
        bars = [bar(START+i*STEP) for i in range(97)]
        bars[0]["high"] = bars[96]["high"] = 110
        record = dict(plan(START), status="SL", entry_at=iso(START), exit_at=iso(START+STEP))
        def check(b):
            return stopped_paths([record, dict(record, status="SKIPPED")], {"ETHUSD": Timeline(b)})
        self.assertEqual(check(bars)["target_reached_later"], 0)
        bars[95]["high"] = 106
        self.assertEqual(check(bars)["target_reached_later"], 1)
        self.assertEqual(check(bars[2:])["complete_tails"], 0)
        record.update(direction="SHORT", trade_plan={"take_profit": 95})
        bars[9]["low"] = 94
        self.assertEqual(check(bars)["target_reached_later"], 1)

    def test_account_matches_forward_ledger_including_overlap_fees_and_duplicates(self):
        a = START+2*STEP
        bars = [bar(a), bar(a+STEP, high=106), bar(a+2*STEP, low=98)]
        signals = [plan(START), plan(START), plan(START+STEP), plan(START+2*STEP)]
        end = a+DAY+2*STEP
        forward = reconcile(self.path, signals, lambda pair: bars, clock(end))
        result = simulate(signals, {"ETHUSD": Timeline(bars)}, DEFAULTS, START, end)
        self.assertEqual(result["counts"], {"TP": 1, "SKIPPED": 1, "SL": 1})
        for field in ("balance_eur", "counts", "wins", "costs_eur", "max_drawdown_pct", "profit_factor"):
            self.assertEqual(result[field], forward[field])
        self.assertAlmostEqual(result["gross_eur"] - result["costs_eur"], result["net_eur"], places=5)

    def test_journal_to_account_rejects_altered_signal_or_balance_without_network(self):
        import run_signal_guard as runner
        bars = series()
        pair, i = "ETHUSD", 745
        t = bars[i]["ts"]
        with (patch("signal_engine.scarica_candele_ohlc", return_value=bars[i+1-LOOKBACK:i+2]),
              patch.object(runner.segnale_crypto_binance, "recupera_ultimo_alert_inviato", return_value=None),
              patch.object(runner.segnale_crypto_binance, "append_signal") as save,
              patch.object(runner.segnale_crypto_binance, "invia_telegram") as send,
              patch.object(runner, "_ingest_dashboard"), patch.dict("os.environ", DASHBOARD_ONLY="1"),
              patch("signal_history.datetime") as dt):
            dt.now.return_value = clock(t+STEP+1)
            runner.controlla_coppia_con_timing_guard(pair)
            send.assert_not_called()
            row = save.call_args.args[0]
        self.assertEqual(row["signal_candle_utc"], iso(t))
        self.assertTrue(row["paper_eligible"])
        self.assertEqual(row["closed_bar_count"], LOOKBACK)
        now = clock(t+2*STEP+DAY)
        paper = reconcile(self.path, [row], lambda p: bars, now)
        events = read_events(self.path)
        (self.root / "recent.json").write_text(json.dumps({pair: bars}))
        def check(data, stats):
            summary = dict(evaluated_at_utc=now.isoformat(), paper=stats)
            (self.root / "summary.json").write_text(json.dumps(summary))
            (self.root / "signal_outcomes.jsonl").write_text(json.dumps(data))
            comparison = compare_live(self.root, events)
            self.assertEqual(comparison["pairs_by_candle"], {iso(t): [pair]})
            self.assertEqual(comparison["candles_by_pair_count"], {1: 1})
            return comparison["passed"]
        self.assertTrue(check(row, paper))
        self.assertFalse(check(dict(row, score=0), paper))
        self.assertFalse(check(row, dict(paper, balance_eur=0)))
        self.assertFalse(check(dict(row, paper_eligible=False), paper))
