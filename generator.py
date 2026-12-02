"""
generator.py
Calls Gemini and returns a clean result for ONE prospect.
Handles: retries (with backoff), JSON parsing, banned-phrase rewrite.
"""

import json
import os
import random
import re
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from prompts import (
    SYSTEM_PROMPT,
    build_fix_prompt,
    build_user_prompt,
    find_banned_phrases,
)

load_dotenv()

RETRYABLE_CODES = {429, 500, 503, 504}  # temporary: wait and retry
REQUIRED_KEYS = ("subject", "email", "follow_up")


class GenerationError(Exception):
    """Raised when we could not produce a usable email."""


def _get_model() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-4")


def _get_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise GenerationError("GEMINI_API_KEY is missing. Add it to your .env file.")
    return genai.Client(api_key=api_key)


# ---------------------------------------------------------------
# Low-level: one prompt -> raw text, with retry + backoff
# ---------------------------------------------------------------
def _call_gemini(client: genai.Client, prompt: str, attempts: int = 6):
    """Return (raw_text, model_used). Raises GenerationError if all attempts fail."""
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        temperature=0.8,
    )
    model = _get_model()
    last_error = "unknown error"

    for attempt in range(1, attempts + 1):
        try:
            response = client.models.generate_content(
                model=model, contents=prompt, config=config
            )
            if response.text:
                return response.text, model
            last_error = f"{model} returned an empty response"
            if attempt < attempts:
                time.sleep(2)
                continue
            break
        except errors.APIError as e:
            last_error = f"{model}: {e.code} {e.message}"
            if e.code in RETRYABLE_CODES and attempt < attempts:
                # waits about 2, 4, 8, 16, 30 seconds (plus a little jitter)
                wait = min(2 ** attempt, 30) + random.uniform(0, 1)
                time.sleep(wait)
                continue
            break  # permanent error (404, 400, 403...) or out of attempts

    raise GenerationError(f"Model is busy or unavailable. Last error: {last_error}")


# ---------------------------------------------------------------
# Parsing and cleaning
# ---------------------------------------------------------------
def _parse_json(raw: str) -> dict:
    """Parse the model's JSON, tolerating code fences or stray text."""
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise GenerationError("Model did not return JSON.")
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError as e:
            raise GenerationError(f"Could not parse model JSON: {e}")

    if not isinstance(data, dict):
        raise GenerationError("Model JSON was not an object.")

    missing = [k for k in REQUIRED_KEYS if not str(data.get(k, "")).strip()]
    if missing:
        raise GenerationError(f"Model JSON is missing: {', '.join(missing)}")

    return data


def _clean(text: str) -> str:
    """Remove em dashes (a common AI tell) and tidy whitespace."""
    text = str(text).replace(" — ", ", ").replace("—", ", ").replace(" – ", ", ")
    text = re.sub(r"[ \t]+\n", "\n", text)       # trailing spaces
    text = re.sub(r"\n{3,}", "\n\n", text)       # extra blank lines
    return text.strip()


# ---------------------------------------------------------------
# Public function: this is what the app calls
# ---------------------------------------------------------------
def generate_email(
    profile: str,
    tone: str,
    goal: str,
    sender_info: str = "",
    prospect_name: str = "",
) -> dict:
    """
    Returns a dict:
      {
        "subject": str, "email": str, "follow_up": str,
        "hooks": list[str], "model": str, "warnings": list[str]
      }
    Raises GenerationError if nothing usable could be produced.
    """
    if not profile or not profile.strip():
        raise GenerationError("The prospect profile is empty.")

    client = _get_client()
    prompt = build_user_prompt(profile, tone, goal, sender_info, prospect_name)
    warnings: list[str] = []

    # Attempt 1 (with one extra try if the JSON was malformed)
    data, model_used = None, ""
    last_parse_error = GenerationError("Could not generate an email.")
    for _ in range(2):
        raw, model_used = _call_gemini(client, prompt)
        try:
            data = _parse_json(raw)
            break
        except GenerationError as e:
            last_parse_error = e
    if data is None:
        raise last_parse_error

    # Banned-phrase check: rewrite once if any slipped through
    combined = f"{data['subject']} {data['email']} {data['follow_up']}"
    found = find_banned_phrases(combined)
    if found:
        try:
            raw, model_used = _call_gemini(client, build_fix_prompt(prompt, found))
            retry_data = _parse_json(raw)
            retry_text = f"{retry_data['subject']} {retry_data['email']} {retry_data['follow_up']}"
            still_found = find_banned_phrases(retry_text)
            data = retry_data
            if still_found:
                warnings.append("Contains phrases that may sound generic: " + ", ".join(still_found))
        except GenerationError:
            warnings.append("Contains phrases that may sound generic: " + ", ".join(found))

    hooks = data.get("hooks", [])
    if not isinstance(hooks, list):
        hooks = [str(hooks)]

    return {
        "subject": _clean(data["subject"]),
        "email": _clean(data["email"]),
        "follow_up": _clean(data["follow_up"]),
        "hooks": [_clean(h) for h in hooks],
        "model": model_used,
        "warnings": warnings,
    }