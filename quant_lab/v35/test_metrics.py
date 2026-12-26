import unittest

from quant_lab.v35.metrics import summarize


class MetricsTests(unittest.TestCase):
    def test_known_values(self):
        got = summarize([0.10, -0.05, 0.0])
        self.assertAlmostEqual(got["net_pct"], 4.5)
        self.assertAlmostEqual(got["profit_factor_weekly"], 2.0)
        self.assertAlmostEqual(got["win_rate_weekly_pct"], 50.0)
        self.assertAlmostEqual(got["max_drawdown_weekly_pct"], 5.0)

    def test_all_cash(self):
        got = summarize([0.0, 0.0])
        self.assertIsNone(got["sharpe"])
        self.assertIsNone(got["win_rate_weekly_pct"])


if __name__ == "__main__":
    unittest.main()
