"""Turn pasted, semi-structured text into a nested record dict — locally.

Users often have their data as a plain "Key: Value" dump grouped under section
headers (copied from a doc, a CRM, an email…). This converts that text into the
nested dict shape that :class:`RecordParser` already understands.

PRIVACY: runs 100% locally — pure parsing, no LLM, no network. This matters
especially because such dumps routinely contain SSNs, card numbers and other
PII that must never reach an external model.

Format understood::

    Personal Info            ← a line with no colon starts a new section
    First Name: Sophie       ← "Key: Value" becomes a field in that section
    Last Name: Verbeke
    SSN: 669205068
"""
from __future__ import annotations

import re
from typing import Any


def _snake(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text.strip())
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text)
    return text.strip("_").lower()


def text_to_record(text: str) -> dict[str, Any]:
    """Parse a 'Key: Value' + section-header text block into a nested dict."""
    record: dict[str, Any] = {}
    section: str | None = None

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue

        # "Key: Value" line → a field (split on the FIRST colon only, so values
        # like "October 1, 2030 at 5:00 AM" keep their inner colons).
        if ":" in line:
            key_part, _, value = line.partition(":")
            key = _snake(key_part)
            value = value.strip()
            if key and value:
                if section:
                    record.setdefault(section, {})[key] = value
                else:
                    record[key] = value
                continue

        # otherwise it's a section header
        sec = _snake(line)
        if sec:
            section = sec
            record.setdefault(section, {})

    # drop sections that never received any fields (e.g. parent-only headers)
    return {k: v for k, v in record.items() if v not in ({}, "", None)}
