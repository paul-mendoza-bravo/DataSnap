"""Records API router.

A record is any structured JSON dict (insurance intake, KYC, onboarding…).
It is parsed into a flat, typed profile that the autofill engine maps
against web-form fields. Records live in memory only — no PII on disk.
"""
from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.services.datasnap import store
from backend.services.datasnap.field_parser import DataProfile, RecordParser
from backend.services.datasnap.text_record import text_to_record

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/records", tags=["records"])

_parser = RecordParser()


class RecordInput(BaseModel):
    data: dict[str, Any] = Field(..., description="Arbitrary nested record JSON.")
    display_name: Optional[str] = None


class RecordSummary(BaseModel):
    profile_id: str
    display_name: str
    field_count: int
    sections: list[str]


def _summary(profile: DataProfile) -> RecordSummary:
    sections: list[str] = []
    for f in profile.fields:
        if f.section not in sections:
            sections.append(f.section)
    return RecordSummary(
        profile_id=profile.profile_id,
        display_name=profile.display_name,
        field_count=len(profile.fields),
        sections=sections,
    )


@router.post("", response_model=RecordSummary)
async def create_record(inp: RecordInput):
    """Parse a record dict into a profile and make it the current one."""
    if not inp.data:
        raise HTTPException(status_code=422, detail="Record data is empty.")
    profile = _parser.parse(
        inp.data,
        profile_id=str(uuid.uuid4())[:8],
        display_name=inp.display_name,
    )
    store.put_profile(profile, make_current=True)
    logger.info("Record created: %s (%d fields)", profile.display_name, len(profile.fields))
    return _summary(profile)


class TextInput(BaseModel):
    text: str = Field(..., description="Unstructured 'Key: Value' text to parse locally.")
    display_name: Optional[str] = None


@router.post("/from-text", response_model=RecordSummary)
async def create_record_from_text(inp: TextInput):
    """Parse pasted 'Key: Value' text into a record — fully local, no LLM."""
    data = text_to_record(inp.text)
    if not data:
        raise HTTPException(
            status_code=422,
            detail="No encontré líneas tipo “Campo: Valor” en ese texto.",
        )
    profile = _parser.parse(
        data,
        profile_id=str(uuid.uuid4())[:8],
        display_name=inp.display_name,
    )
    store.put_profile(profile, make_current=True)
    logger.info("Record created from text: %s (%d fields)", profile.display_name, len(profile.fields))
    return _summary(profile)


@router.get("/current", response_model=RecordSummary)
async def current_record():
    profile = store.get_current()
    if profile is None:
        raise HTTPException(status_code=404, detail="No record loaded. POST /api/records first.")
    return _summary(profile)


@router.get("/current/fields")
async def current_record_fields():
    """Full field list of the current record (values redacted if sensitive)."""
    profile = store.get_current()
    if profile is None:
        raise HTTPException(status_code=404, detail="No record loaded. POST /api/records first.")
    return [
        {
            "key": f.key,
            "label": f.label,
            "value": "••••" if f.sensitive else f.value,
            "category": f.category,
            "section": f.section,
            "sensitive": f.sensitive,
        }
        for f in profile.fields
    ]


@router.get("/current/value")
async def current_record_value(key: str, section: Optional[str] = None):
    """Real (un-redacted) value for one field — used by click-to-copy.

    Resolved on demand and kept local; sensitive values stay redacted in the
    list view but are copyable here so the agent can paste them into a form.
    """
    profile = store.get_current()
    if profile is None:
        raise HTTPException(status_code=404, detail="No record loaded.")
    for f in profile.fields:
        if f.key == key and (section is None or f.section == section):
            return {"key": f.key, "label": f.label, "value": f.value}
    raise HTTPException(status_code=404, detail="Field not found.")


@router.delete("")
async def clear_records():
    store.clear()
    return {"ok": True, "message": "All records cleared."}
