import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")

SYSTEM = (
    "You explain automated trading-chart readouts to a retail trader. "
    "Use ONLY the numbers provided. Do not invent news, prices or levels. "
    "In under 90 words: (1) what the readout says in plain English, "
    "(2) the main risk, (3) what would invalidate the setup. "
    "No hype, and never tell the user to buy or sell."
)


def explain_with_gemini(signal_text: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"parts": [{"text": signal_text}]}],
        "generationConfig": {"maxOutputTokens": 1024},
    }
    for attempt in range(2):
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
    return ""


def explain_with_deepseek(signal_text: str) -> str:
    response = requests.post(
        "https://api.deepseek.com/chat/completions",
        headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"},
        json={
            "model": DEEPSEEK_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": signal_text},
            ],
            "max_tokens": 1024,
        },
        timeout=30,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("DeepSeek response did not contain text")
    return content.strip()


def explain(signal_text: str) -> str:
    if API_KEY:
        try:
            note = explain_with_gemini(signal_text)
            if note:
                return note
            if DEEPSEEK_API_KEY:
                print("Gemini returned an empty explanation; trying DeepSeek.")
            else:
                print("Gemini returned an empty explanation.")
        except (
            requests.RequestException,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
        ) as e:
            fallback = "; trying DeepSeek" if DEEPSEEK_API_KEY else ""
            print(f"Gemini explain failed{fallback}: {e}")

    if DEEPSEEK_API_KEY:
        try:
            note = explain_with_deepseek(signal_text)
            if note:
                return note
            print("DeepSeek returned an empty explanation.")
        except (
            requests.RequestException,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
        ) as e:
            print(f"DeepSeek explain failed: {e}")
    elif not API_KEY:
        print("No AI explanation provider is configured.")
    return ""


def with_ai(signal_text: str) -> str:
    note = explain(signal_text)
    return f"{signal_text}\n\n🤖 {note}" if note else signal_text
