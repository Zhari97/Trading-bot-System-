import math
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from signal_engine import ContestoMercato
from signal_engine_replay_adapter_fast import analyze_context_at
from validation.robustness import HOUR, bootstrap, boundaries, split_records, study, verify_hours

START = datetime(2024, 1, 1, tzinfo=timezone.utc)


def bars(n):
    rows = []
    for i in range(n):
        time = START + i * HOUR
        p = 100 + 3 * math.sin(i / 5)
        rows.append(dict(timestamp=time.isoformat(), open=p, close=p, high=p + 1,
                         low=p - 1, volume=10, close_timestamp=int(time.timestamp()) * 1000 + 3599999))
    return rows


class RobustnessTests(unittest.TestCase):
    def test_calendar_and_time_zone(self):
        local = datetime(2025, 3, 1, 0, 30, tzinfo=timezone(timedelta(hours=1)))
        dates = boundaries(local)
        self.assertEqual([date.strftime("%Y-%m-%d") for date in dates],
                         ["2023-02-01", "2024-02-01", "2024-06-01", "2025-02-01"])
        self.assertEqual((dates[-1] - dates[0]) // HOUR, 731 * 24)
        with self.assertRaises(ValueError):
            boundaries(datetime(2025, 2, 1))

    def test_gaps_duplicates_disorder_and_invalid_closes(self):
        rows = bars(4)
        end = START + 4 * HOUR
        verify_hours(rows, START, end)
        for bad in (rows[:-1], [rows[0], *rows[:3]], list(reversed(rows)),
                    [*rows[:3], dict(rows[3], close_timestamp=int(end.timestamp()) * 1000)],
                    [*rows[:3], dict(rows[3], low=float("nan"))],
                    [*rows[:3], dict(rows[3], high=10)]):
            with self.assertRaises(ValueError):
                verify_hours(bad, START, end)

    def test_future_candles_do_not_change_decision(self):
        candles = bars(140)
        full = ContestoMercato(candles)
        for index in (60, 87, 118):
            before = analyze_context_at(ContestoMercato(candles[:index + 1]), index)
            after = analyze_context_at(full, index)
            for key in ("score", "classificazione", "risultati", "trade_plan"):
                self.assertEqual(before.get(key), after.get(key))

    def test_embargo_and_boundary_entries(self):
        dates = [START + i * HOUR for i in (0, 12, 16, 24)]
        records = [dict(candle_index=i, timestamp=(START + i * HOUR).isoformat(), bars=1)
                   for i in (2, 11, 12, 15, 16, 22)]
        groups, excluded = split_records(records, dates)
        self.assertEqual(excluded, [11, 15])
        self.assertEqual([r["candle_index"] for r in groups["oos"]], [16, 22])
        self.assertEqual(groups["validation"][0]["candle_index"], 12)
        self.assertNotIn("partition", records[0])

    def test_fixed_path_compounds_allocated_returns(self):
        result = bootstrap([1] * 11, trials=20)
        self.assertAlmostEqual(result["return_pct"]["p50"], 100 * (1.0005**11 - 1))
        self.assertEqual(result["negative_paths_pct"], 0)
        self.assertEqual(result["drawdown_p95_pct"], 0)
        self.assertIsNone(bootstrap([10] * 9))

    def test_resampling_is_reproducible_and_changes_terminal_value(self):
        sample = [-1] * 10 + [1] * 10
        result = bootstrap(sample, trials=250)
        self.assertEqual(result, bootstrap(sample, trials=250))
        self.assertLess(result["return_pct"]["p5"], 0)
        self.assertGreater(result["return_pct"]["p95"], 0)
        self.assertGreater(result["drawdown_p95_pct"], 0)

    def test_accounting_uses_only_final_period_for_bootstrap(self):
        dates = [START + i * HOUR for i in (0, 50, 70, 100)]
        records = []
        for i in (10, 52, *range(70, 100, 2)):
            records.append(dict(candle_index=i, bars=1, timestamp=(START + i * HOUR).isoformat(),
                                entry=100, direction="SHORT", score=12, take_profit=95, stop_loss=101,
                                regime="RANGE", outcome="SL" if i >= 70 else "TP",
                                exit=101 if i >= 70 else 95))
        with patch("validation.robustness.replay_timeframe", return_value={
            "records": records, "signals": len(records)
        }):
            result = study(bars(100), dates)
        self.assertEqual(result["bootstrap"]["negative_paths_pct"], 100)
        self.assertAlmostEqual(result["bootstrap"]["return_pct"]["p50"],
                               100 * ((1 - 0.0126 * 0.05)**15 - 1))
        self.assertEqual(result["partitions"]["oos"]["sides"]["SHORT"]["closed"], 15)
        self.assertEqual(result["oos_checks"]["base"]["status"], "INSUFFICIENT_SAMPLE")
