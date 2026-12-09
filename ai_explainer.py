import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

SYSTEM = (
    "You explain automated trading-chart readouts to a retail trader. "
    "Use ONLY the numbers provided. Do not invent news, prices or levels. "
    "In under 90 words: (1) what the readout says in plain English, "
    "(2) the main risk, (3) what would invalidate the setup. "
    "No hype, and never tell the user to buy or sell."
)


def explain(signal_text: str) -> str:
    if not API_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"parts": [{"text": signal_text}]}],
        "generationConfig": {"maxOutputTokens": 1024},
    }
    for attempt in range(2):
        try:
            r = requests.post(
                url, headers={"x-goog-api-key": API_KEY}, json=body, timeout=30
            )
            if r.status_code in (429, 500, 503) and attempt == 0:
                time.sleep(2)  # busy server: wait briefly, try once more
                continue
            r.raise_for_status()

            cand = r.json()["candidates"][0]
            parts = cand.get("content", {}).get("parts", [])
            # Join ALL visible text parts (skip internal "thought" parts)
            text = "".join(
                p["text"] for p in parts if p.get("text") and not p.get("thought")
            ).strip()
            if cand.get("finishReason") == "MAX_TOKENS":
                print("AI note may be cut off (hit the token limit)")
            return text
        except Exception as e:
            print(f"AI explain failed: {e}")
            return ""
    return ""


def with_ai(signal_text: str) -> str:
    note = explain(signal_text)
    return f"{signal_text}\n\n🤖 {note}" if note else signal_text
