import time
from datetime import datetime

from analysis import analyse, SYMBOLS
from notifier import send_message

CHECK_EVERY_MINUTES = 15
last_bias = {}  # remembers the previous signal for each symbol


def run_once():
    for symbol in SYMBOLS:
        try:
            result = analyse(symbol)
        except Exception as e:
            print(f"{symbol}: failed ({e})")
            continue

        bias = result["bias"]
        previous = last_bias.get(symbol)

        if bias != previous:
            last_bias[symbol] = bias
            if bias in ("BUY", "SELL"):
                send_message(result["text"])
                print(f"{symbol}: new signal {bias} sent")
            elif previous in ("BUY", "SELL"):
                send_message(f"{symbol}: signal cleared, now WAIT")
                print(f"{symbol}: signal cleared")
            else:
                print(f"{symbol}: WAIT")
        else:
            print(f"{symbol}: no change ({bias})")


if __name__ == "__main__":
    send_message("Signal bot started ✅")
    try:
        while True:
            print(f"\nChecking at {datetime.now():%H:%M:%S}")
            run_once()
            time.sleep(CHECK_EVERY_MINUTES * 60)
    except KeyboardInterrupt:
        print("\nStopped.")