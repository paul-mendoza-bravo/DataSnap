"""Settings API router.

Endpoints for reading, saving, and testing user configuration (LLM keys,
vector DB credentials). API keys are never returned in full — only a
redacted hint (last 4 chars).
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from backend.core.config import (
    AppSettings,
    SettingsInput,
    SettingsOutput,
    apply_input,
    load_settings,
    save_settings,
    to_output,
    get_llm_api_key,
    LLMProvider,
    decrypt_value,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsOutput)
async def get_settings():
    """Return current settings with redacted API keys."""
    settings = load_settings()
    return to_output(settings)


@router.put("", response_model=SettingsOutput)
async def put_settings(inp: SettingsInput):
    """Save settings. New API keys are encrypted before persistence."""
    try:
        current = load_settings()
        updated = apply_input(current, inp)
        save_settings(updated)
        return to_output(updated)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/test")
async def test_connection():
    """Test the configured LLM connection with a minimal prompt."""
    settings = load_settings()

    if settings.llm.provider == LLMProvider.NONE:
        return {
            "ok": False,
            "provider": "none",
            "message": "No LLM provider configured. Go to Settings and select one.",
        }

    api_key = decrypt_value(settings.llm.api_key_encrypted)
    if not api_key:
        return {
            "ok": False,
            "provider": settings.llm.provider.value,
            "message": "API key is missing or could not be decrypted.",
        }

    provider = settings.llm.provider
    model = settings.llm.model
    base_url = settings.llm.base_url or None

    try:
        if provider == LLMProvider.OPENAI:
            result = await _test_openai(api_key, model, base_url)
        elif provider == LLMProvider.ANTHROPIC:
            result = await _test_anthropic(api_key, model)
        elif provider == LLMProvider.GOOGLE:
            result = await _test_google(api_key, model)
        elif provider == LLMProvider.LOCAL:
            result = await _test_openai(api_key, model, base_url)  # local uses OpenAI-compatible API
        else:
            result = {"ok": False, "message": f"Unknown provider: {provider}"}

        result["provider"] = provider.value
        result["model"] = model
        return result

    except Exception as exc:
        logger.exception("LLM connection test failed")
        return {
            "ok": False,
            "provider": provider.value,
            "model": model,
            "message": str(exc)[:200],
        }


async def _test_openai(api_key: str, model: str, base_url: str | None) -> dict:
    """Test OpenAI or OpenAI-compatible endpoint."""
    import httpx

    url = (base_url or "https://api.openai.com") + "/v1/chat/completions"
    payload = {
        "model": model or "gpt-4o",
        "messages": [{"role": "user", "content": "Say 'connected' in one word."}],
        "max_tokens": 5,
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code == 200:
        return {"ok": True, "message": "Connection successful."}
    elif resp.status_code == 401:
        return {"ok": False, "message": "Invalid API key (401 Unauthorized)."}
    elif resp.status_code == 429:
        return {"ok": False, "message": "Rate limited (429). Key is valid but quota may be exceeded."}
    else:
        body = resp.text[:150]
        return {"ok": False, "message": f"HTTP {resp.status_code}: {body}"}


async def _test_anthropic(api_key: str, model: str) -> dict:
    """Test Anthropic Claude API."""
    import httpx

    url = "https://api.anthropic.com/v1/messages"
    payload = {
        "model": model or "claude-sonnet-4-20250514",
        "max_tokens": 5,
        "messages": [{"role": "user", "content": "Say 'connected' in one word."}],
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code == 200:
        return {"ok": True, "message": "Connection successful."}
    elif resp.status_code == 401:
        return {"ok": False, "message": "Invalid API key (401 Unauthorized)."}
    elif resp.status_code == 429:
        return {"ok": False, "message": "Rate limited (429). Key is valid but quota may be exceeded."}
    else:
        body = resp.text[:150]
        return {"ok": False, "message": f"HTTP {resp.status_code}: {body}"}


async def _test_google(api_key: str, model: str) -> dict:
    """Test Google Gemini API."""
    import httpx

    model = model or "gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": "Say 'connected' in one word."}]}],
        "generationConfig": {"maxOutputTokens": 5},
    }

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(url, json=payload, headers={"Content-Type": "application/json"})

    if resp.status_code == 200:
        return {"ok": True, "message": "Connection successful."}
    elif resp.status_code in {401, 403}:
        return {"ok": False, "message": "Invalid API key (401/403)."}
    elif resp.status_code == 429:
        return {"ok": False, "message": "Rate limited (429). Key is valid but quota may be exceeded."}
    else:
        body = resp.text[:150]
        return {"ok": False, "message": f"HTTP {resp.status_code}: {body}"}
