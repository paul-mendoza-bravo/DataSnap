from __future__ import annotations

import difflib
import re
from typing import Optional

from pydantic import BaseModel

from backend.services.datasnap.field_parser import DataProfile, DataValue


class PageField(BaseModel):
    tag: str
    type: Optional[str] = None
    name: Optional[str] = None
    id: Optional[str] = None
    placeholder: Optional[str] = None
    label: Optional[str] = None
    ariaLabel: Optional[str] = None
    sectionLabel: Optional[str] = None
    selector: str
    visibleText: Optional[str] = None


class FieldMapping(BaseModel):
    selector: str
    field_label: str
    section_label: str = "Current Section"
    field_type: Optional[str] = None
    profile_key: Optional[str] = None
    profile_label: Optional[str] = None
    value: str = ""
    confidence: float = 0.0
    status: str = "pending"
    needs_review: bool = True
    reason: str = ""


class FieldMapper:
    """Matches scanned web-form fields against a record's typed values."""

    def map_fields(self, page_fields: list[PageField], profile: DataProfile) -> list[FieldMapping]:
        return [self._map_one(field, profile) for field in page_fields]

    def _map_one(self, field: PageField, profile: DataProfile) -> FieldMapping:
        candidates = [(value, self._score(field, value)) for value in profile.fields]
        candidates.sort(key=lambda item: item[1], reverse=True)
        best_value, best_score = candidates[0] if candidates else (None, 0.0)

        if not best_value or best_score < 0.35:
            return FieldMapping(
                selector=field.selector,
                field_label=self._field_label(field),
                section_label=self._section_label(field),
                field_type=field.type,
                confidence=best_score,
                needs_review=True,
                reason="No confident record match found.",
            )

        return FieldMapping(
            selector=field.selector,
            field_label=self._field_label(field),
            section_label=self._section_label(field),
            field_type=field.type,
            profile_key=best_value.key,
            profile_label=best_value.label,
            value=best_value.value,
            confidence=round(best_score, 3),
            needs_review=best_score < 0.78,
            reason=self._reason(best_value, best_score),
        )

    def _score(self, field: PageField, value: DataValue) -> float:
        haystack = self._tokens(" ".join(filter(None, [
            field.name, field.id, field.placeholder, field.label,
            field.ariaLabel, field.visibleText, field.type,
        ])))
        if not haystack:
            return 0.0
        if self._is_optional_empty_field(haystack, value):
            return 0.0

        aliases = {value.key.replace("_", " "), value.label.lower(), *value.aliases}
        if value.category not in {"name", "str", "id"}:
            aliases.add(value.category)
        alias_scores = [self._similarity(haystack, self._tokens(alias)) for alias in aliases if alias]
        score = max(alias_scores or [0.0])

        # An alias that exactly equals the field's own name/id/label is a
        # near-certain match, even for generic words like "state" or "name".
        primary = {self._tokens(t) for t in (field.name, field.id, field.label, field.ariaLabel) if t}
        if any(self._tokens(alias) in primary for alias in aliases if alias):
            score = max(score, 0.95)

        field_type = (field.type or "").lower()
        if value.category == "email" and field_type == "email":
            score += 0.25
        if value.category == "phone" and field_type in {"tel", "phone"}:
            score += 0.25
        if value.category == "password" and field_type == "password":
            score += 0.3
        if value.category == "date" and field_type in {"date", "text"} and any(
            token in haystack for token in ["date", "dob", "birth", "start"]
        ):
            score += 0.15
        if value.category == "zip" and any(token in haystack for token in ["zip", "postal"]):
            score += 0.25

        return min(score, 1.0)

    def _similarity(self, left: str, right: str) -> float:
        if not left or not right:
            return 0.0
        generic_aliases = {"name", "date", "id", "service", "address", "phone", "state"}
        if right in generic_aliases:
            return 0.25 if right in set(left.split()) else 0.0

        left_words = set(left.split())
        right_words = set(right.split())
        overlap = len(left_words & right_words) / max(1, len(right_words))
        sequence = difflib.SequenceMatcher(None, left, right).ratio()
        substring = 1.0 if len(right) >= 5 and (right in left or left in right) else 0.0
        return max(overlap, sequence * 0.85, substring)

    def _tokens(self, text: str) -> str:
        text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text or "")
        text = re.sub(r"[^a-zA-Z0-9]+", " ", text).lower()
        return re.sub(r"\s+", " ", text).strip()

    def _field_label(self, field: PageField) -> str:
        return next(
            (v for v in [field.label, field.ariaLabel, field.placeholder, field.name, field.id, field.selector] if v),
            field.selector,
        )

    def _section_label(self, field: PageField) -> str:
        label = (field.sectionLabel or "").strip()
        return label if label else "Current Section"

    def _reason(self, value: DataValue, score: float) -> str:
        if score >= 0.78:
            return f"Matched by field metadata to {value.label}."
        return f"Possible match to {value.label}; please review before filling."

    def _is_optional_empty_field(self, haystack: str, value: DataValue) -> bool:
        if "middle name" in haystack and value.key != "middle_name":
            return True
        if "secondary phone" in haystack and value.category == "phone":
            return True
        return False
