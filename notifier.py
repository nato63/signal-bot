import os
import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def send_message(text: str) -> bool:
    """Send a text message to your Telegram chat. Returns True if it worked."""
    if not TOKEN or not CHAT_ID or "put_your" in TOKEN:
        print("Missing Telegram settings. Fill in your .env file.")
        return False

    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        r = requests.post(url, json={"chat_id": CHAT_ID, "text": text}, timeout=15)
        r.raise_for_status()
        return True
    except requests.RequestException as e:
        print(f"Failed to send message: {e}")
        return False


if __name__ == "__main__":
    ok = send_message("Test: your signal bot is connected ✅")
    print("Sent!" if ok else "Not sent.")