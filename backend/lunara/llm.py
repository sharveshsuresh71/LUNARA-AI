"""Server-side LLM client for Gemini or Groq. Keys come from environment variables or Streamlit Secrets."""
from __future__ import annotations

import json
import os
import time
from typing import Any

import requests

from lunara.config import Settings, get_settings
from lunara.errors import MalformedOutput, ProviderError, ProviderNotConfigured


def _secret(name: str) -> str:
    """Read an API key from the environment, or from Streamlit Secrets (Streamlit Cloud)."""
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        import streamlit as st
        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return ""


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
RETRYABLE = {429, 500, 502, 503, 504}


def available_providers(settings: Settings | None = None) -> list[str]:
    found = []
    if _secret("GEMINI_API_KEY"):
        found.append("gemini")
    if _secret("GROQ_API_KEY"):
        found.append("groq")
    return found


def active_provider(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    avail = available_providers(settings)
    if not avail:
        raise ProviderNotConfigured(
            "No AI provider is configured. Add GEMINI_API_KEY or GROQ_API_KEY to the server environment "
            "(Hugging Face Space secrets or your local .env) and restart the app."
        )
    if settings.llm_provider in avail:
        return settings.llm_provider
    return avail[0]


def generate_json(system: str, user: str, schema_hint: str, settings: Settings | None = None) -> dict[str, Any]:
    """Call the provider in JSON mode and return the parsed object.

    Retries on rate limits, server errors and timeouts with backoff.
    Raises ProviderError with a friendly message on failure.
    """
    settings = settings or get_settings()
    provider = active_provider(settings)
    prompt = f"{user}\n\nReturn ONLY valid JSON matching this shape:\n{schema_hint}"
    last_error: ProviderError | None = None

    for attempt in range(settings.llm_max_retries + 1):
        try:
            raw = _call_gemini(system, prompt, settings) if provider == "gemini" else _call_groq(system, prompt, settings)
            return parse_json_object(raw)
        except MalformedOutput as exc:
            last_error = ProviderError("The AI returned an unexpected response. Please try again.", detail=exc.detail)
        except ProviderError as exc:
            if not _is_retryable(exc):
                raise
            last_error = exc
        if attempt < settings.llm_max_retries:
            time.sleep(min(2 ** attempt * 2, 10))
    assert last_error is not None
    raise last_error


def _is_retryable(exc: ProviderError) -> bool:
    return exc.detail is not None and exc.detail.startswith("retryable")


def _post(url: str, headers: dict[str, str], body: dict[str, Any], settings: Settings) -> dict[str, Any]:
    try:
        resp = requests.post(url, headers=headers, json=body, timeout=settings.llm_timeout_s)
    except requests.Timeout as exc:
        raise ProviderError("The AI service took too long to respond. Please try again.",
                            detail="retryable timeout") from exc
    except requests.RequestException as exc:
        raise ProviderError("A network error occurred while contacting the AI service. Check the connection and try again.",
                            detail="retryable network") from exc

    if resp.status_code == 401 or resp.status_code == 403:
        raise ProviderError("The AI provider rejected the API key. Check the key in the server settings.",
                            detail=f"auth {resp.status_code}")
    if resp.status_code == 429:
        raise ProviderError("The AI service is rate-limited right now. Please wait a moment and try again.",
                            detail="retryable 429")
    if resp.status_code in RETRYABLE:
        raise ProviderError("The AI service is temporarily unavailable. Please try again shortly.",
                            detail=f"retryable {resp.status_code}")
    if resp.status_code >= 400:
        raise ProviderError("The AI service could not process this request.", detail=f"http {resp.status_code}")
    try:
        return resp.json()
    except ValueError as exc:
        raise MalformedOutput("Invalid response from AI service.", detail="non-json response") from exc


def _call_gemini(system: str, prompt: str, settings: Settings) -> str:
    key = _secret("GEMINI_API_KEY")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    data = _post(GEMINI_URL.format(model=settings.gemini_model), {"x-goog-api-key": key,
                 "Content-Type": "application/json"}, body, settings)
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise MalformedOutput("The AI returned no content (it may have been blocked by safety filters).",
                              detail="gemini empty") from exc


def _call_groq(system: str, prompt: str, settings: Settings) -> str:
    key = _secret("GROQ_API_KEY")
    body = {
        "model": settings.groq_model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
    }
    data = _post(GROQ_URL, {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                 body, settings)
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise MalformedOutput("The AI returned no content.", detail="groq empty") from exc


def parse_json_object(raw: str) -> dict[str, Any]:
    """Parse model output, tolerating code fences or leading/trailing prose."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise MalformedOutput("Malformed AI response.", detail="no json object")
        try:
            obj = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            raise MalformedOutput("Malformed AI response.", detail="json decode") from exc
    if not isinstance(obj, dict):
        raise MalformedOutput("Malformed AI response.", detail="not an object")
    return obj
