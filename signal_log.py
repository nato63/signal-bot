import csv
import math
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

LOG_PATH = Path(__file__).with_name("signal_log.csv")
FIELDS = (
    "id",
    "timestamp_utc",
    "symbol",
    "bias",
    "signal_price",
    "stop",
    "target",
    "outcome",
    "exit_price",
)
OUTCOMES = {"WIN", "LOSS", "BREAKEVEN"}


def record_signal(result, path=LOG_PATH):
    if result["bias"] not in ("BUY", "SELL"):
        raise ValueError("only BUY and SELL signals can be tracked")

    signal_id = uuid4().hex[:12].upper()
    row = {
        "id": signal_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "symbol": result["symbol"],
        "bias": result["bias"],
        "signal_price": result["price"],
        "stop": result["stop"],
        "target": result["target"],
        "outcome": "",
        "exit_price": "",
    }
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    return signal_id


def record_outcome(signal_id, outcome, exit_price=None, path=LOG_PATH):
    normalized_outcome = outcome.upper()
    if normalized_outcome not in OUTCOMES:
        raise ValueError("outcome must be WIN, LOSS, or BREAKEVEN")
    if exit_price is not None and (
        not math.isfinite(exit_price) or exit_price <= 0
    ):
        raise ValueError("exit price must be a positive number")
    if not path.exists():
        raise ValueError("signal log does not exist yet")

    with path.open("r", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    matching = next((row for row in rows if row["id"] == signal_id.upper()), None)
    if matching is None:
        raise ValueError(f"unknown signal ID: {signal_id}")
    if matching["outcome"]:
        raise ValueError(f"signal {signal_id} already has an outcome")

    matching["outcome"] = normalized_outcome
    matching["exit_price"] = "" if exit_price is None else exit_price
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
