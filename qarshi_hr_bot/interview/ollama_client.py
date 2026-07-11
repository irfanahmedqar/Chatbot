"""Thin wrapper around the Ollama HTTP API running on the RDC."""
import json

import requests
from django.conf import settings


class OllamaError(Exception):
    pass


def list_models():
    """Return the list of model names pulled on the Ollama server."""
    url = f"{settings.OLLAMA_BASE_URL}/api/tags"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise OllamaError(f"Could not reach Ollama at {url}: {exc}") from exc
    data = resp.json()
    return [m["name"] for m in data.get("models", [])]


def chat(messages, model=None, temperature=0.4, fmt=None):
    """Call Ollama /api/chat and return the assistant text.

    messages: list of {"role": "system|user|assistant", "content": str}
    fmt: pass "json" to force JSON output (used for extraction).
    """
    model = model or settings.OLLAMA_MODEL
    url = f"{settings.OLLAMA_BASE_URL}/api/chat"
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if fmt:
        payload["format"] = fmt
    try:
        resp = requests.post(url, json=payload, timeout=settings.OLLAMA_TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise OllamaError(
            f"Ollama request failed ({url}, model='{model}'): {exc}"
        ) from exc
    data = resp.json()
    return data.get("message", {}).get("content", "").strip()


def chat_json(messages, model=None, temperature=0.2):
    """Call the model in JSON mode and parse the result into a dict."""
    raw = chat(messages, model=model, temperature=temperature, fmt="json")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Best-effort: pull the first {...} block out of the text.
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(raw[start : end + 1])
            except json.JSONDecodeError:
                pass
        raise OllamaError(f"Model did not return valid JSON:\n{raw}")
