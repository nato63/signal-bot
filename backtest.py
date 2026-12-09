import numpy as np
import pandas as pd

from analysis import SYMBOLS, add_indicators, get_data

PERIOD = "730d"     # Yahoo allows about 2 years of 1h data
INTERVAL = "1h"
SL_ATR = 1.5        # stop distance in ATRs (same as the live bot)
TP_ATR = 3.0        # target distance in ATRs
MAX_HOLD = 48       # close the trade after this many candles
SPLIT = 0.70        # first 70% = "training", last 30% = "unseen"

# Estimated round-trip cost as a fraction of price. Adjust to your broker.
COST = {"default": 0.0002, "BTC-USD": 0.0010, "GC=F": 0.0003}


def backtest(symbol):
    df = add_indicators(get_data(symbol, INTERVAL, PERIOD)).dropna()
    n = len(df)
    o, h, l, c = (df[x].values for x in ("open", "high", "low", "close"))
    atr = df["atr"].values

    # Same voting rules as analysis.py
    score = (
        np.where(df.ema20 > df.ema50, 1, -1)
        + np.where(df.macd > df.macd_signal, 1, -1)
        + np.where(df.rsi < 30, 1, 0)
        - np.where(df.rsi > 70, 1, 0)
    )

    cost_pct = COST.get(symbol, COST["default"])
    trades = []  # (entry_time, R result)
    i = 0
    while i < n - 2:
        if score[i] >= 2:
            side = 1
        elif score[i] <= -2:
            side = -1
        else:
            i += 1
            continue

        entry = o[i + 1]                  # enter at the NEXT candle's open
        risk = SL_ATR * atr[i]
        stop = entry - side * risk
        target = entry + side * TP_ATR * atr[i]
        end = min(i + 1 + MAX_HOLD, n)

        exit_price, j = None, i + 1
        while j < end:
            hit_stop = l[j] <= stop if side == 1 else h[j] >= stop
            hit_tp = h[j] >= target if side == 1 else l[j] <= target
            if hit_stop:                  # stop first if both hit (pessimistic)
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
        trades.append((df.index[i + 1], pnl / risk))
        i = j + 1                         # one trade at a time

    split_time = df.index[int(n * SPLIT)]
    return trades, split_time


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


if __name__ == "__main__":
    all_train, all_test = [], []
    for symbol in SYMBOLS:
        try:
            trades, split_time = backtest(symbol)
        except Exception as e:
            print(f"{symbol}: failed ({e})")
            continue
        train = [r for t, r in trades if t < split_time]
        test = [r for t, r in trades if t >= split_time]
        all_train += train
        all_test += test
        print(symbol)
        summarize("earlier 70%", train)
        summarize("unseen 30% ", test)

    print("\nALL SYMBOLS COMBINED")
    summarize("earlier 70%", all_train)
    summarize("unseen 30% ", all_test)