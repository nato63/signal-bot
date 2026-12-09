import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import requests

from ai_explainer import explain
from analysis import analyse, SYMBOLS
from notifier import send_message, TOKEN, CHAT_ID

CHECK_EVERY_MINUTES = 5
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


def analyse_safe(symbol):
    try:
        return analyse(symbol)
    except Exception as e:
        return {
            "symbol": symbol,
            "bias": "ERROR",
            "text": f"{symbol}: couldn't analyse ({e})",
        }


def send_signal(result):
    """Send the readout immediately, then the AI note as a follow-up."""
    send_message(result["text"])
    if result["bias"] != "ERROR":
        note = explain(result["text"])
        if note:
            send_message(f"🤖 {note}")


def run_once():
    """Automatic check: message only when a signal appears, flips, or clears."""
    for symbol in SYMBOLS:
        result = analyse_safe(symbol)
        bias = result["bias"]
        if bias == "ERROR":
            print(result["text"])
            continue

        previous = last_bias.get(symbol)
        if bias != previous:
            last_bias[symbol] = bias
            if bias in ("BUY", "SELL"):
                send_signal(result)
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
        send_message("Analysing, one moment...")
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(analyse_safe, SYMBOLS))
            for r in results:  # readouts first, fast
                send_message(r["text"])
            notes = list(
                pool.map(  # then AI notes, in parallel
                    lambda r: "" if r["bias"] == "ERROR" else explain(r["text"]),
                    results,
                )
            )
        for r, note in zip(results, notes):
            if note:
                send_message(f"🤖 {r['symbol']}: {note}")
    elif cmd == "/analyse" and len(parts) > 1:
        sym = parts[1].upper()
        if sym not in ALIASES and sym.isalpha() and len(sym) == 6:
            sym += "=X"  # so /analyse USDJPY works
        send_signal(analyse_safe(ALIASES.get(sym, sym)))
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
