import csv
import tempfile
import unittest
from pathlib import Path

from signal_log import record_outcome, record_signal


class SignalLogTests(unittest.TestCase):
    def test_record_signal_and_outcome(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signals.csv"
            signal_id = record_signal(
                {
                    "symbol": "EURUSD=X",
                    "bias": "BUY",
                    "price": 1.1,
                    "stop": 1.09,
                    "target": 1.12,
                },
                path,
            )

            record_outcome(signal_id, "win", 1.12, path)

            with path.open(newline="", encoding="utf-8") as file:
                row = next(csv.DictReader(file))
            self.assertEqual(row["id"], signal_id)
            self.assertEqual(row["outcome"], "WIN")
            self.assertEqual(row["exit_price"], "1.12")

    def test_reject_unknown_or_duplicate_outcomes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signals.csv"
            signal_id = record_signal(
                {
                    "symbol": "BTC-USD",
                    "bias": "SELL",
                    "price": 60000,
                    "stop": 61000,
                    "target": 57000,
                },
                path,
            )
            with self.assertRaisesRegex(ValueError, "unknown signal ID"):
                record_outcome("NOTFOUND", "WIN", path=path)

            record_outcome(signal_id, "LOSS", path=path)
            with self.assertRaisesRegex(ValueError, "already has an outcome"):
                record_outcome(signal_id, "WIN", path=path)


if __name__ == "__main__":
    unittest.main()
