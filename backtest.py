import math
import os

import numpy as np
import pandas as pd

from analysis import SIGNAL_SCORE_THRESHOLD, SYMBOLS, add_indicators, get_data

PERIOD = "730d"     # Yahoo allows about 2 years of 1h data
INTERVAL = "1h"
SL_ATR = 1.5        # stop distance in ATRs (same as the live bot)
TP_ATR = 3.0        # target distance in ATRs
MAX_HOLD = 48       # close the trade after this many candles
SPLIT = 0.70        # retained for callers of backtest(); report uses walk-forward windows
WALK_FORWARD_FOLDS = 4

# Approximate all-in round-trip costs as a fraction of price; replace with broker data.
# Override in .env with e.g. BACKTEST_COSTS=EURUSD=X:0.0005,GC=F:0.0010
DEFAULT_COSTS = {
    "default": 0.0010,
    "EURUSD=X": 0.0004,
    "GBPUSD=X": 0.0005,
    "USDJPY=X": 0.0004,
    "GC=F": 0.0010,
    "BTC-USD": 0.0020,
}


def load_costs():
    costs = DEFAULT_COSTS.copy()
    for item in os.getenv("BACKTEST_COSTS", "").split(","):
        if not item.strip():
            continue
        try:
            symbol, value = item.rsplit(":", 1)
            cost = float(value)
        except ValueError as exc:
            raise ValueError(
                "BACKTEST_COSTS entries must use SYMBOL:DECIMAL format"
            ) from exc
        if not symbol.strip() or not math.isfinite(cost) or cost < 0:
            raise ValueError(f"Invalid BACKTEST_COSTS entry: {item}")
        costs[symbol.strip()] = cost
    return costs


COSTS = load_costs()


def backtest_data(symbol, df, min_score):
    n = len(df)
    if n < 3:
        raise ValueError("not enough historical candles to backtest")
    o, h, l, c = (df[x].values for x in ("open", "high", "low", "close"))
    atr = df["atr"].values

    score = (
        np.where(df.ema20 > df.ema50, 1, -1)
        + np.where(df.macd > df.macd_signal, 1, -1)
        + np.where(df.rsi < 30, 1, 0)
        - np.where(df.rsi > 70, 1, 0)
    )

    cost_pct = COSTS.get(symbol, COSTS["default"])
    trades = []  # (entry time, exit time, R result)
    i = 0
    while i < n - 2:
        if score[i] >= min_score:
            side = 1
        elif score[i] <= -min_score:
            side = -1
        else:
            i += 1
            continue

        entry = o[i + 1]                  # enter at the NEXT candle's open
        risk = SL_ATR * atr[i]
        if risk <= 0:
            i += 1
            continue
        stop = entry - side * risk
        target = entry + side * TP_ATR * atr[i]
        end = min(i + 1 + MAX_HOLD, n)

        exit_price, j = None, i + 1
        while j < end:
            hit_stop = l[j] <= stop if side == 1 else h[j] >= stop
            hit_tp = h[j] >= target if side == 1 else l[j] <= target
            if hit_stop:                  # stop first if both hit (pessimistic)
                if side == 1 and o[j] < stop:
                    exit_price = o[j]
                elif side == -1 and o[j] > stop:
                    exit_price = o[j]
                else:
                    exit_price = stop
                break
            if hit_tp:
                exit_price = target
                break
            j += 1
        if exit_price is None:            # timed out: close at market
            j = end - 1
            exit_price = c[j]

        pnl = side * (exit_price - entry) - entry * cost_pct
        trades.append((df.index[i + 1], df.index[j], pnl / risk))
        i = j + 1                         # one trade at a time

    return trades


def backtest(symbol, min_score=SIGNAL_SCORE_THRESHOLD):
    df = add_indicators(get_data(symbol, INTERVAL, PERIOD)).dropna()
    trades = backtest_data(symbol, df, min_score)
    legacy_trades = [(entry, result) for entry, _, result in trades]
    split_time = df.index[int(len(df) * SPLIT)]
    return legacy_trades, split_time


def summarize(label, rs):
    if len(rs) == 0:
        print(f"  {label}: no trades")
        return
    s = pd.Series(rs)
    wins, losses = s[s > 0], s[s <= 0]
    pf = wins.sum() / abs(losses.sum()) if losses.sum() != 0 else float("inf")
    equity = s.cumsum()
    max_dd = (equity.cummax() - equity).max()
    print(
        f"  {label}: {len(s)} trades | win rate {len(wins) / len(s):.0%} | "
        f"avg {s.mean():+.2f}R | profit factor {pf:.2f} | "
        f"total {s.sum():+.1f}R | max drawdown {max_dd:.1f}R"
    )


def walk_forward_windows(index, folds=WALK_FORWARD_FOLDS):
    first_test = len(index) // 2
    boundaries = np.linspace(first_test, len(index), folds + 1, dtype=int)
    return [
        (index[start], index[end - 1])
        for start, end in zip(boundaries, boundaries[1:])
        if end > start
    ]


if __name__ == "__main__":
    thresholds = sorted({2, 3, SIGNAL_SCORE_THRESHOLD})
    combined = {threshold: [] for threshold in thresholds}
    print(
        "Walk-forward results (first half is history; "
        "last half is split into windows)"
    )
    print("Cost rates are approximate all-in round-trip fractions of price.")
    for symbol in SYMBOLS:
        try:
            data = add_indicators(get_data(symbol, INTERVAL, PERIOD)).dropna()
            windows = walk_forward_windows(data.index)
        except Exception as e:
            print(f"{symbol}: failed ({e})")
            continue
        if not windows:
            print(f"{symbol}: failed (not enough candles for walk-forward windows)")
            continue

        cost = COSTS.get(symbol, COSTS["default"])
        for threshold in thresholds:
            try:
                trades = backtest_data(symbol, data, threshold)
            except Exception as e:
                print(f"{symbol} threshold {threshold}: failed ({e})")
                continue
            is_live = " (live)" if threshold == SIGNAL_SCORE_THRESHOLD else ""
            print(f"\n{symbol} | score threshold {threshold}{is_live} | cost {cost:.4%}")
            out_of_sample = []
            for number, (start, end) in enumerate(windows, 1):
                prior = [r for entry, exit_, r in trades if exit_ < start]
                forward = [
                    r
                    for entry, exit_, r in trades
                    if start <= entry <= end and exit_ <= end
                ]
                out_of_sample.extend(forward)
                summarize(f"window {number} prior", prior)
                summarize(f"window {number} forward", forward)
            combined[threshold].extend(out_of_sample)
            summarize("all forward windows", out_of_sample)

    for threshold in thresholds:
        print(f"\nALL SYMBOLS | score threshold {threshold}")
        summarize("all forward windows", combined[threshold])