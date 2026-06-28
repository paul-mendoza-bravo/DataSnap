"""Application settings with encrypted API key storage.

Settings are persisted to ``.data/settings.local.json`` (git-ignored).
API keys are encrypted at rest using Fernet via :mod:`backend.core.crypto`.
"""
from __future__ import annotations

import json
import logging
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from backend.core.crypto import decrypt_value, encrypt_value, redact_key

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_DATA_DIR = _PROJECT_ROOT / ".data"
_SETTINGS_FILE = _DATA_DIR / "settings.local.json"


# ── Enums ─────────────────────────────────────────────────────────────

class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    LOCAL = "local"
    NONE = "none"


class VectorProvider(str, Enum):
    QDRANT = "qdrant"
    LOCAL = "local"
    NONE = "none"


# ── Models ────────────────────────────────────────────────────────────

class LLMSettings(BaseModel):
    provider: LLMProvider = LLMProvider.NONE
    api_key_encrypted: str = ""
    model: str = ""
    base_url: str = ""


class VectorSettings(BaseModel):
    provider: VectorProvider = VectorProvider.NONE
    api_key_encrypted: str = ""
    url: str = ""
    collection_name: str = "datasnap"


class AppSettings(BaseModel):
    """Full application settings persisted to disk."""
    llm: LLMSettings = Field(default_factory=LLMSettings)
    vector: VectorSettings = Field(default_factory=VectorSettings)
    configured: bool = False


# ── Public input / output models (for API) ────────────────────────────

class SettingsInput(BaseModel):
    """What the frontend sends when saving settings."""
    llm_provider: Optional[str] = None
    llm_api_key: Optional[str] = None
    llm_model: Optional[str] = None
    llm_base_url: Optional[str] = None
    vector_provider: Optional[str] = None
    vector_api_key: Optional[str] = None
    vector_url: Optional[str] = None
    vector_collection: Optional[str] = None


class SettingsOutput(BaseModel):
    """What the frontend receives — keys are redacted."""
    llm_provider: str = "none"
    llm_api_key_hint: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    vector_provider: str = "none"
    vector_api_key_hint: str = ""
    vector_url: str = ""
    vector_collection: str = "datasnap"
    configured: bool = False


# ── Default models per provider ───────────────────────────────────────

DEFAULT_MODELS = {
    LLMProvider.OPENAI: "gpt-4o",
    LLMProvider.ANTHROPIC: "claude-sonnet-4-20250514",
    LLMProvider.GOOGLE: "gemini-2.5-flash",
    LLMProvider.LOCAL: "local-model",
}


# ── Persistence ───────────────────────────────────────────────────────

def _ensure_data_dir() -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> AppSettings:
    """Load settings from disk. Returns defaults if file doesn't exist."""
    if not _SETTINGS_FILE.exists():
        return AppSettings()
    try:
        raw = json.loads(_SETTINGS_FILE.read_text(encoding="utf-8"))
        return AppSettings(**raw)
    except Exception as exc:
        logger.warning("Could not load settings: %s — using defaults", exc)
        return AppSettings()


def save_settings(settings: AppSettings) -> None:
    """Persist settings to disk."""
    _ensure_data_dir()
    _SETTINGS_FILE.write_text(
        json.dumps(settings.model_dump(), indent=2),
        encoding="utf-8",
    )
    logger.info("Settings saved to %s", _SETTINGS_FILE)


def apply_input(current: AppSettings, inp: SettingsInput) -> AppSettings:
    """Merge user input into current settings, encrypting new keys."""

    # LLM
    if inp.llm_provider is not None:
        current.llm.provider = LLMProvider(inp.llm_provider)
    if inp.llm_api_key is not None and inp.llm_api_key != "":
        current.llm.api_key_encrypted = encrypt_value(inp.llm_api_key)
    if inp.llm_model is not None:
        current.llm.model = inp.llm_model
    elif current.llm.model == "" and current.llm.provider != LLMProvider.NONE:
        current.llm.model = DEFAULT_MODELS.get(current.llm.provider, "")
    if inp.llm_base_url is not None:
        current.llm.base_url = inp.llm_base_url

    # Vector
    if inp.vector_provider is not None:
        current.vector.provider = VectorProvider(inp.vector_provider)
    if inp.vector_api_key is not None and inp.vector_api_key != "":
        current.vector.api_key_encrypted = encrypt_value(inp.vector_api_key)
    if inp.vector_url is not None:
        current.vector.url = inp.vector_url
    if inp.vector_collection is not None:
        current.vector.collection_name = inp.vector_collection

    # Mark as configured if at least LLM provider is set
    current.configured = current.llm.provider != LLMProvider.NONE

    return current


def to_output(settings: AppSettings) -> SettingsOutput:
    """Convert internal settings to a safe output with redacted keys."""
    llm_key_plain = decrypt_value(settings.llm.api_key_encrypted)
    vec_key_plain = decrypt_value(settings.vector.api_key_encrypted)

    return SettingsOutput(
        llm_provider=settings.llm.provider.value,
        llm_api_key_hint=redact_key(llm_key_plain) if llm_key_plain else "",
        llm_model=settings.llm.model,
        llm_base_url=settings.llm.base_url,
        vector_provider=settings.vector.provider.value,
        vector_api_key_hint=redact_key(vec_key_plain) if vec_key_plain else "",
        vector_url=settings.vector.url,
        vector_collection=settings.vector.collection_name,
        configured=settings.configured,
    )


def get_llm_api_key() -> str:
    """Return the decrypted LLM API key (for internal use only)."""
    settings = load_settings()
    return decrypt_value(settings.llm.api_key_encrypted)


def get_vector_api_key() -> str:
    """Return the decrypted Vector DB API key (for internal use only)."""
    settings = load_settings()
    return decrypt_value(settings.vector.api_key_encrypted)
