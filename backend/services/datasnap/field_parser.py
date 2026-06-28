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


def _stringify(value: Any) -> str:
    """Render a JSON scalar exactly as the user would expect to see it."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _singular(word: str) -> str:
    w = word.strip()
    lower = w.lower()
    if lower.endswith("ies") and len(w) > 3:
        return w[:-3] + "y"
    if lower.endswith("ses") and len(w) > 3:
        return w[:-2]
    if lower.endswith("s") and not lower.endswith("ss") and len(w) > 1:
        return w[:-1]
    return w


class RecordParser:
    """Flattens any nested record (dicts AND lists) into DataValue fields.

    Runs entirely locally — no LLM, no network. Tenant data never leaves
    the process, which is required for handling real customer records.
    """

    def parse(self, data: dict[str, Any], profile_id: str = "current",
              display_name: str | None = None) -> DataProfile:
        fields: list[DataValue] = []
        self._walk(data, parent_section="Information", out=fields, key_prefix="")
        fields = self._dedupe(fields)
        name = display_name or self._display_name(fields)
        return DataProfile(profile_id=profile_id, display_name=name, fields=fields, raw=data)

    def _walk(self, node: Any, parent_section: str, out: list[DataValue], key_prefix: str) -> None:
        if not isinstance(node, dict):
            return
        for raw_key, val in node.items():
            self._handle(str(raw_key), val, parent_section, out, key_prefix)

    def _handle(self, raw_key: str, val: Any, parent_section: str,
                out: list[DataValue], key_prefix: str) -> None:
        if isinstance(val, dict):
            # Nested object → its own section. Keys stay un-prefixed so common
            # fields (first_name, email…) still match form inputs cleanly.
            self._walk(val, parent_section=_humanize(raw_key), out=out, key_prefix=key_prefix)
        elif isinstance(val, list):
            self._walk_list(raw_key, val, parent_section, out, key_prefix)
        elif val is not None and _stringify(val).strip() != "":
            key = f"{key_prefix}{_snake(raw_key)}" if key_prefix else _snake(raw_key)
            out.append(self._make_value(key, raw_key, _stringify(val), parent_section))

    def _walk_list(self, raw_key: str, items: list[Any], parent_section: str,
                   out: list[DataValue], key_prefix: str) -> None:
        items = [i for i in items if i is not None and (not isinstance(i, str) or i.strip() != "")]
        if not items:
            return

        # List of scalars → one joined field (e.g. tags → "a, b, c").
        if all(not isinstance(i, (dict, list)) for i in items):
            key = f"{key_prefix}{_snake(raw_key)}" if key_prefix else _snake(raw_key)
            joined = ", ".join(_stringify(i).strip() for i in items)
            out.append(self._make_value(key, raw_key, joined, parent_section))
            return

        # List of objects/sublists → one numbered section per item, with
        # index-prefixed keys so nothing collides or gets dropped.
        singular = _singular(_humanize(raw_key))
        for idx, item in enumerate(items, start=1):
            section = f"{singular} {idx}"
            item_prefix = f"{key_prefix}{_snake(raw_key)}_{idx}_"
            if isinstance(item, dict):
                self._walk(item, parent_section=section, out=out, key_prefix=item_prefix)
            elif isinstance(item, list):
                self._walk_list(raw_key, item, section, out, item_prefix)
            else:
                out.append(self._make_value(f"{item_prefix}{_snake(raw_key)}", raw_key,
                                            _stringify(item), section))

    def _make_value(self, key: str, raw_key: str, value: str, section: str) -> DataValue:
        key = _snake(key)
        base = _snake(raw_key)  # category/aliases use the bare field name, not the path
        category = _infer_category(base, value)
        aliases = list(FIELD_ALIASES.get(base, [_humanize(raw_key).lower()]))
        sensitive = any(h in key for h in SENSITIVE_HINTS) or any(h in base for h in SENSITIVE_HINTS)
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
        # Dedupe per (section, key): the same field name in two different
        # sections is legitimately distinct data and must be preserved.
        seen: set[tuple[str, str]] = set()
        out: list[DataValue] = []
        for f in fields:
            marker = (f.section, f.key)
            if marker in seen:
                continue
            seen.add(marker)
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
