"""Generic record parser.

Turns an arbitrary structured record (any nested JSON dict) into a flat list of
typed `DataValue` fields that the field mapper can match against web-form
inputs. There is NO domain-specific schema — any record shape works.
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field


class DataValue(BaseModel):
    key: str
    label: str
    value: str
    category: str
    section: str = "Information"
    aliases: list[str] = Field(default_factory=list)
    confidence: float = 1.0
    sensitive: bool = False


class DataProfile(BaseModel):
    profile_id: str
    display_name: str
    source: str = "record"
    fields: list[DataValue] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[\d\s().-]{7,}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$|^\d{1,2}/\d{1,2}/\d{2,4}$")
ZIP_RE = re.compile(r"^\d{5}(?:-\d{4})?$")

# Industry-neutral aliases improve matching against common form labels.
FIELD_ALIASES: dict[str, list[str]] = {
    "first_name": ["first", "first name", "given name"],
    "last_name": ["last", "last name", "surname", "family name"],
    "full_name": ["full name", "name", "applicant name"],
    "email": ["email", "email address", "e-mail"],
    "phone": ["phone", "phone number", "mobile", "cell", "telephone"],
    "date_of_birth": ["dob", "birth", "date of birth", "birth date"],
    "street_address": ["street", "address", "street address"],
    "unit": ["unit", "apt", "apartment", "suite"],
    "city": ["city"],
    "state": ["state", "province"],
    "zip_code": ["zip", "zipcode", "zip code", "postal code"],
    "username": ["username", "user id", "login"],
    "password": ["password", "passcode"],
    "company": ["company", "organization", "employer"],
}

SENSITIVE_HINTS = ("ssn", "social security", "password", "card", "cvc", "cvv", "secret", "license")


def _humanize(key: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", key)
    text = re.sub(r"[_\-]+", " ", text)
    return text.strip().title()


def _snake(key: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", key)
    return re.sub(r"[\s\-]+", "_", text).strip("_").lower()


def _infer_category(key: str, value: str) -> str:
    k = key.lower()
    if "password" in k:
        return "password"
    if "email" in k or EMAIL_RE.match(value):
        return "email"
    if "phone" in k or "mobile" in k or (PHONE_RE.match(value) and any(t in k for t in ("phone", "tel", "mobile"))):
        return "phone"
    if "zip" in k or "postal" in k or ZIP_RE.match(value):
        return "zip"
    if any(t in k for t in ("date", "dob", "birth")) or DATE_RE.match(value):
        return "date"
    return "str"


class RecordParser:
    """Flattens a nested record dict into DataValue fields."""

    def parse(self, data: dict[str, Any], profile_id: str = "current",
              display_name: str | None = None) -> DataProfile:
        fields: list[DataValue] = []
        self._walk(data, parent_section="Information", out=fields)
        fields = self._dedupe(fields)
        name = display_name or self._display_name(fields)
        return DataProfile(profile_id=profile_id, display_name=name, fields=fields, raw=data)

    def _walk(self, node: Any, parent_section: str, out: list[DataValue]) -> None:
        if isinstance(node, dict):
            for raw_key, val in node.items():
                if isinstance(val, dict):
                    self._walk(val, parent_section=_humanize(str(raw_key)), out=out)
                elif isinstance(val, list):
                    continue  # lists (e.g. repeated items) are out of scope for v1
                elif val is not None and str(val).strip() != "":
                    out.append(self._make_value(str(raw_key), str(val), parent_section))

    def _make_value(self, raw_key: str, value: str, section: str) -> DataValue:
        key = _snake(raw_key)
        category = _infer_category(key, value)
        aliases = list(FIELD_ALIASES.get(key, [_humanize(raw_key).lower()]))
        sensitive = any(h in key for h in SENSITIVE_HINTS)
        return DataValue(
            key=key,
            label=_humanize(raw_key),
            value=value,
            category=category,
            section=section,
            aliases=aliases,
            sensitive=sensitive,
        )

    def _dedupe(self, fields: list[DataValue]) -> list[DataValue]:
        seen: set[str] = set()
        out: list[DataValue] = []
        for f in fields:
            if f.key in seen:
                continue
            seen.add(f.key)
            out.append(f)
        return out

    def _display_name(self, fields: list[DataValue]) -> str:
        by_key = {f.key: f.value for f in fields}
        if "full_name" in by_key:
            return by_key["full_name"]
        first = by_key.get("first_name", "")
        last = by_key.get("last_name", "")
        if first or last:
            return f"{first} {last}".strip()
        return "Record"
