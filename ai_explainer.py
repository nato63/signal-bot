import os

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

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
        "generationConfig": {"maxOutputTokens": 300},
    }
    try:
        r = requests.post(
            url, headers={"x-goog-api-key": API_KEY}, json=body, timeout=30
        )
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"AI explain failed: {e}")
        return ""


def with_ai(signal_text: str) -> str:
    note = explain(signal_text)
    return f"{signal_text}\n\n🤖 {note}" if note else signal_text
