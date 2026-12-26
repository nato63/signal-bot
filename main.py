import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import requests

from ai_explainer import explain
from analysis import analyse, SYMBOLS
from notifier import send_message, TOKEN, CHAT_ID
from signal_log import record_outcome, record_signal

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
    send_message(tracked_text(result))
    if result["bias"] != "ERROR":
        note = explain(result["text"])
        if note:
            send_message(f"🤖 {note}")


def tracked_text(result):
    if result["bias"] not in ("BUY", "SELL"):
        return result["text"]
    try:
        signal_id = record_signal(result)
    except OSError as e:
        print(f"Signal tracking failed for {result['symbol']}: {e}")
        send_message(f"⚠️ Could not save {result['symbol']} to the signal log.")
        return result["text"]
    return f"{result['text']}\nTracking ID: {signal_id}"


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
        payload = r.json()
    except (requests.RequestException, ValueError) as e:
        print(f"Telegram getUpdates failed: {e}")
        time.sleep(5)
        return []
    if not isinstance(payload, dict):
        print("Telegram getUpdates returned an invalid response")
        time.sleep(5)
        return []
    if not r.ok or not payload.get("ok"):
        detail = payload.get("description", f"HTTP {r.status_code}")
        print(f"Telegram getUpdates failed: {detail}")
        time.sleep(5)
        return []
    return payload.get("result", [])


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
            "/outcome ID WIN|LOSS|BREAKEVEN [exit price] - record a result\n"
            "/list - show watched pairs\n"
            "Tracked results are saved locally in signal_log.csv"
        )
    elif cmd == "/list":
        send_message("Watching: " + ", ".join(SYMBOLS))
    elif cmd == "/signals":
        send_message("Analysing, one moment...")
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(analyse_safe, SYMBOLS))
            for r in results:  # readouts first, fast
                send_message(tracked_text(r))
            notes = list(
                pool.map(  # then AI notes, in parallel
                    lambda r: "" if r["bias"] == "ERROR" else explain(r["text"]),
                    results,
                )
            )
        for r, note in zip(results, notes):
            if note:
                send_message(f"🗣 {r['symbol']}: {note}")
    elif cmd == "/outcome":
        if len(parts) not in (3, 4):
            send_message("Usage: /outcome ID WIN|LOSS|BREAKEVEN [exit price]")
            return
        try:
            exit_price = float(parts[3]) if len(parts) == 4 else None
            record_outcome(parts[1], parts[2], exit_price)
        except (OSError, ValueError) as e:
            print(f"Could not record outcome: {e}")
            send_message(f"Could not record outcome: {e}")
        else:
            send_message(f"Outcome saved for signal {parts[1].upper()}.")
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
