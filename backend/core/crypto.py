"""Symmetric encryption helpers for API keys at rest.

Uses Fernet (AES-128-CBC + HMAC-SHA256) from the ``cryptography`` package.
The master key is loaded from the environment variable DATASNAP_SECRET_KEY.
If absent, a fresh key is generated and written to ``.env`` so subsequent
runs reuse the same key transparently.
"""
from __future__ import annotations

import os
import logging
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"
_KEY_ENV = "DATASNAP_SECRET_KEY"

_fernet: Fernet | None = None


def _load_or_create_key() -> bytes:
    """Return the master key, creating one if it doesn't exist yet."""
    key = os.environ.get(_KEY_ENV, "").strip()
    if key:
        return key.encode()

    # Try reading from .env file directly (in case python-dotenv hasn't loaded it)
    if _ENV_FILE.exists():
        for line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith(f"{_KEY_ENV}=") and not line.startswith("#"):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    os.environ[_KEY_ENV] = val
                    return val.encode()

    # Generate a fresh key
    new_key = Fernet.generate_key()
    logger.info("Generated new master encryption key — persisting to .env")

    # Append to .env (create if needed)
    with open(_ENV_FILE, "a", encoding="utf-8") as f:
        f.write(f"\n{_KEY_ENV}={new_key.decode()}\n")
    os.environ[_KEY_ENV] = new_key.decode()
    return new_key


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(_load_or_create_key())
    return _fernet


def encrypt_value(plaintext: str) -> str:
    """Encrypt a plaintext string and return a URL-safe base64 token."""
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_value(ciphertext: str) -> str:
    """Decrypt a Fernet token back to plaintext. Returns '' on failure."""
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except (InvalidToken, Exception) as exc:
        logger.warning("Failed to decrypt value: %s", exc)
        return ""


def redact_key(value: str) -> str:
    """Show only the last 4 characters of a key: 'sk-abc...z123' → '••••z123'."""
    if not value or len(value) <= 4:
        return "••••"
    return "••••" + value[-4:]
