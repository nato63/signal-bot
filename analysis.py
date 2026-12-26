import os

import pandas as pd
import yfinance as yf
from dotenv import load_dotenv

load_dotenv()

# Edit SYMBOLS in your .env file, no code change needed
SYMBOLS = [
    s.strip()
    for s in os.getenv("SYMBOLS", "EURUSD=X,GBPUSD=X,GC=F,BTC-USD").split(",")
    if s.strip()
]
SIGNAL_SCORE_THRESHOLD = int(os.getenv("SIGNAL_SCORE_THRESHOLD", "2"))
if not 1 <= SIGNAL_SCORE_THRESHOLD <= 3:
    raise ValueError("SIGNAL_SCORE_THRESHOLD must be between 1 and 3")


def get_data(symbol: str, interval: str = "1h", period: str = "30d") -> pd.DataFrame:
    df = yf.Ticker(symbol).history(period=period, interval=interval)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close"]].dropna()

    # Drop the last candle if it's still forming
    if len(df) > 1:
        candle_end = df.index[-1] + pd.Timedelta(interval)
        if candle_end > pd.Timestamp.now(tz=df.index.tz):
            df = df.iloc[:-1]
    return df


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    c = df["close"]

    df["ema20"] = c.ewm(span=20, adjust=False).mean()
    df["ema50"] = c.ewm(span=50, adjust=False).mean()

    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    df["rsi"] = 100 - 100 / (1 + gain / loss)

    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    df["macd"] = macd
    df["macd_signal"] = macd.ewm(span=9, adjust=False).mean()

    true_range = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - c.shift()).abs(),
            (df["low"] - c.shift()).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["atr"] = true_range.ewm(alpha=1 / 14, adjust=False).mean()
    return df


def fmt(x: float) -> str:
    if x < 10:
        return f"{x:.5f}"  # EURUSD, GBPUSD
    if x < 1000:
        return f"{x:.3f}"  # JPY pairs
    return f"{x:.2f}"  # gold, BTC


def analyse(symbol: str, interval: str = "1h") -> dict:
    df = add_indicators(get_data(symbol, interval)).dropna()
    last = df.iloc[-1]

    score = 0
    reasons = []

    if last.ema20 > last.ema50:
        score += 1
        reasons.append("EMA20 above EMA50 (uptrend)")
    else:
        score -= 1
        reasons.append("EMA20 below EMA50 (downtrend)")

    if last.macd > last.macd_signal:
        score += 1
        reasons.append("MACD bullish")
    else:
        score -= 1
        reasons.append("MACD bearish")

    if last.rsi > 70:
        score -= 1
        reasons.append(f"RSI {last.rsi:.0f}: overbought")
    elif last.rsi < 30:
        score += 1
        reasons.append(f"RSI {last.rsi:.0f}: oversold")
    else:
        reasons.append(f"RSI {last.rsi:.0f}: neutral")

    price, atr = last.close, last.atr
    if score >= SIGNAL_SCORE_THRESHOLD:
        bias = "BUY"
        sl, tp = price - 1.5 * atr, price + 3 * atr
    elif score <= -SIGNAL_SCORE_THRESHOLD:
        bias = "SELL"
        sl, tp = price + 1.5 * atr, price - 3 * atr
    else:
        bias, sl, tp = "WAIT", None, None

    text = f"{symbol} ({interval})\nBias: {bias}\nPrice: {fmt(price)}\n"
    text += "\n".join(f"- {r}" for r in reasons)
    if sl is not None:
        text += f"\nSuggested stop: {fmt(sl)}\nSuggested target: {fmt(tp)}"

    return {
        "symbol": symbol,
        "bias": bias,
        "price": float(price),
        "stop": float(sl) if sl is not None else None,
        "target": float(tp) if tp is not None else None,
        "text": text,
    }


if __name__ == "__main__":
    for s in SYMBOLS:
        try:
            print(analyse(s)["text"])
        except Exception as e:
            print(f"{s}: failed ({e})")
        print("-" * 30)
