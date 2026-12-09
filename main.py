import time
from datetime import datetime

import requests

from ai_explainer import with_ai
from analysis import analyse, SYMBOLS
from notifier import send_message, TOKEN, CHAT_ID

CHECK_EVERY_MINUTES = 15
last_bias = {}  # remembers the previous signal for each symbol

# Friendly names you can type in Telegram
ALIASES = {
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "GOLD": "GC=F",
    "XAUUSD": "GC=F",
    "BTC": "BTC-USD",
    "BTCUSD": "BTC-USD",
}


def run_once():
    """Automatic check: message only when a signal appears, flips, or clears."""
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
                send_message(with_ai(result["text"]))  # <- AI note added
                print(f"{symbol}: new signal {bias} sent")
            elif previous in ("BUY", "SELL"):
                send_message(f"{symbol}: signal cleared, now WAIT")
                print(f"{symbol}: signal cleared")
            else:
                print(f"{symbol}: WAIT")
        else:
            print(f"{symbol}: no change ({bias})")


def get_updates(offset=None, timeout=30):
    """Ask Telegram for new messages sent to the bot."""
    url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"
    try:
        r = requests.get(
            url, params={"offset": offset, "timeout": timeout}, timeout=timeout + 10
        )
        return r.json().get("result", [])
    except requests.RequestException:
        time.sleep(5)
        return []


def reply_analysis(symbol):
    try:
        send_message(with_ai(analyse(symbol)["text"]))  # <- AI note added
    except Exception as e:
        send_message(f"{symbol}: couldn't analyse ({e})")


def handle_command(text):
    parts = text.strip().split()
    if not parts:
        return
    cmd = parts[0].lower().split("@")[0]

    if cmd in ("/start", "/help"):
        send_message(
            "Commands:\n"
            "/signals - analyse all watched pairs\n"
            "/analyse SYMBOL - e.g. /analyse EURUSD\n"
            "/list - show watched pairs"
        )
    elif cmd == "/list":
        send_message("Watching: " + ", ".join(SYMBOLS))
    elif cmd == "/signals":
        for s in SYMBOLS:
            reply_analysis(s)
    elif cmd == "/analyse" and len(parts) > 1:
        sym = parts[1].upper()
        if sym not in ALIASES and sym.isalpha() and len(sym) == 6:
            sym += "=X"  # so /analyse USDJPY works
        reply_analysis(ALIASES.get(sym, sym))
    else:
        send_message("Unknown command. Send /help")


if __name__ == "__main__":
    send_message("Signal bot started ✅")

    # Skip any messages sent while the bot was off
    old = get_updates(offset=-1, timeout=0)
    offset = old[-1]["update_id"] + 1 if old else None

    next_check = 0
    try:
        while True:
            if time.time() >= next_check:
                print(f"\nChecking at {datetime.now():%H:%M:%S}")
                run_once()
                next_check = time.time() + CHECK_EVERY_MINUTES * 60

            for update in get_updates(offset):
                offset = update["update_id"] + 1
                msg = update.get("message") or {}
                # Only obey YOUR chat; ignore anyone else who finds the bot
                if str(msg.get("chat", {}).get("id")) != str(CHAT_ID):
                    continue
                if msg.get("text"):
                    handle_command(msg["text"])
    except KeyboardInterrupt:
        print("\nStopped.")
