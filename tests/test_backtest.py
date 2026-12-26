import unittest

import pandas as pd

from backtest import backtest_data


class BacktestTests(unittest.TestCase):
    def test_strict_threshold_and_gap_through_stop(self):
        index = pd.date_range("2025-01-01", periods=4, freq="h")
        data = pd.DataFrame(
            {
                "open": [100.0, 100.0, 97.0, 97.0],
                "high": [101.0, 101.0, 98.0, 98.0],
                "low": [99.0, 99.0, 96.0, 96.0],
                "close": [100.0, 100.0, 97.0, 97.0],
                "ema20": [101.0] * 4,
                "ema50": [100.0] * 4,
                "macd": [1.0] * 4,
                "macd_signal": [0.0] * 4,
                "rsi": [50.0] * 4,
                "atr": [1.0] * 4,
            },
            index=index,
        )

        trades = backtest_data("EURUSD=X", data, min_score=2)

        self.assertEqual(len(trades), 1)
        self.assertEqual(trades[0][1], index[2])
        self.assertAlmostEqual(trades[0][2], -3.04 / 1.5)
        self.assertEqual(backtest_data("EURUSD=X", data, min_score=3), [])


if __name__ == "__main__":
    unittest.main()
