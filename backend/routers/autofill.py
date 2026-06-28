"""Autofill API router — the scan → map → fill pipeline.

Flow:
  1. POST /api/autofill/open   {url}        → opens the form in Chromium
  2. POST /api/autofill/scan                → scans fields, maps vs. record
  3. POST /api/autofill/fill   {overrides?} → fills mapped fields, reports results
  4. POST /api/autofill/close               → closes the browser

Scan results are cached per session so /fill can run without re-sending
mappings; the frontend may override individual values before filling.
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.services.datasnap import snappy, store
from backend.services.datasnap.browser import get_session
from backend.services.datasnap.field_mapper import FieldMapper, FieldMapping
from backend.services.datasnap.filler import FillResult, fill_selector
from backend.services.datasnap.scanner import page_metadata, scan_page

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/autofill", tags=["autofill"])

_mapper = FieldMapper()
_last_mappings: list[FieldMapping] = []


class OpenInput(BaseModel):
    url: str = Field(..., description="URL of the web form to open.")


class ScanOutput(BaseModel):
    page_url: Optional[str] = None
    page_title: Optional[str] = None
    provider_name: Optional[str] = None
    total_fields: int = 0
    mapped_fields: int = 0
    mappings: list[FieldMapping] = Field(default_factory=list)


class FillOverride(BaseModel):
    selector: str
    value: str


class FillInput(BaseModel):
    min_confidence: float = Field(0.35, ge=0.0, le=1.0)
    include_needs_review: bool = True
    overrides: list[FillOverride] = Field(default_factory=list)
    skip_selectors: list[str] = Field(default_factory=list)


class FillOutput(BaseModel):
    attempted: int
    filled: int
    failed: int
    results: list[FillResult]


@router.post("/open")
async def open_form(inp: OpenInput):
    """Open the target form in the shared Chromium instance."""
    if not inp.url.lower().startswith(("http://", "https://", "file://")):
        raise HTTPException(status_code=422, detail="URL must start with http(s):// or file://")
    session = get_session()
    try:
        page = await session.open(inp.url)
    except Exception as exc:
        logger.exception("Could not open %s", inp.url)
        raise HTTPException(status_code=502, detail=f"Could not open URL: {str(exc)[:150]}")
    meta = await page_metadata(page)
    return {"ok": True, **meta}


@router.post("/scan", response_model=ScanOutput)
async def scan_form():
    """Scan the open page and map its fields against the current record."""
    global _last_mappings

    profile = store.get_current()
    if profile is None:
        raise HTTPException(status_code=409, detail="No record loaded. POST /api/records first.")

    session = get_session()
    if not session.is_active:
        raise HTTPException(status_code=409, detail="No page open. POST /api/autofill/open first.")

    page = await session.page()
    try:
        fields = await scan_page(page)
    except Exception as exc:
        logger.exception("Scan failed")
        raise HTTPException(status_code=502, detail=f"Scan failed: {str(exc)[:150]}")

    mappings = _mapper.map_fields(fields, profile)
    _last_mappings = mappings
    meta = await page_metadata(page)

    mapped = [m for m in mappings if m.profile_key]
    logger.info("Scanned %d fields, mapped %d against record '%s'",
                len(fields), len(mapped), profile.display_name)
    return ScanOutput(
        **meta,
        total_fields=len(mappings),
        mapped_fields=len(mapped),
        mappings=mappings,
    )


@router.post("/fill", response_model=FillOutput)
async def fill_form(inp: FillInput | None = None):
    """Fill the fields mapped by the last scan, honoring user overrides."""
    inp = inp or FillInput()

    if not _last_mappings:
        raise HTTPException(status_code=409, detail="Nothing scanned yet. POST /api/autofill/scan first.")

    session = get_session()
    if not session.is_active:
        raise HTTPException(status_code=409, detail="Browser page was closed. Open and scan again.")
    page = await session.page()

    override_by_selector = {o.selector: o.value for o in inp.overrides}
    skip = set(inp.skip_selectors)

    targets: list[tuple[str, str, Optional[str]]] = []
    for m in _last_mappings:
        if m.selector in skip:
            continue
        if m.selector in override_by_selector:
            targets.append((m.selector, override_by_selector[m.selector], m.field_label))
            continue
        if not m.profile_key or not m.value:
            continue
        if m.confidence < inp.min_confidence:
            continue
        if m.needs_review and not inp.include_needs_review:
            continue
        targets.append((m.selector, m.value, m.field_label))

    results: list[FillResult] = []
    for selector, value, label in targets:
        result = await fill_selector(page, selector, value)
        result.field_label = label
        results.append(result)

    filled = sum(1 for r in results if r.ok)
    logger.info("Fill complete: %d/%d fields filled", filled, len(results))
    return FillOutput(
        attempted=len(results),
        filled=filled,
        failed=len(results) - filled,
        results=results,
    )


class CommandInput(BaseModel):
    text: str = Field(..., description="Natural-language instruction for Snappy.")


@router.post("/command", response_model=snappy.SnappyResult)
async def command(inp: CommandInput):
    """Snappy: interpret a text instruction and return edits to the mappings.

    Runs fully locally (no LLM). Value-set edits are also applied to the
    server-side scan so a later /fill stays consistent with what the user
    told Snappy.
    """
    profile = store.get_current()
    result = snappy.interpret(inp.text, _last_mappings, profile)

    by_selector = {m.selector: m for m in _last_mappings}
    for action in result.actions:
        mapping = by_selector.get(action.selector)
        if mapping is not None and action.op == "set_value":
            mapping.value = action.value
    return result


@router.get("/screenshot")
async def screenshot(full_page: bool = False, quality: int = 55):
    """JPEG of the current browser page. Viewport-sized by default so the
    live view's click coordinates map 1:1 onto the page. JPEG keeps the
    live-view frames small and fast to encode."""
    session = get_session()
    if not session.is_active:
        raise HTTPException(status_code=409, detail="No page open. POST /api/autofill/open first.")
    page = await session.page()
    img = await page.screenshot(
        full_page=full_page, type="jpeg", quality=max(20, min(90, quality))
    )
    return Response(
        content=img,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


class InteractInput(BaseModel):
    type: str = Field(..., description="click | type | key | scroll")
    x: Optional[float] = None
    y: Optional[float] = None
    text: Optional[str] = None
    key: Optional[str] = None
    dy: Optional[float] = None


@router.post("/interact")
async def interact(inp: InteractInput):
    """Forward a user interaction from the live view to the real page."""
    session = get_session()
    if not session.is_active:
        raise HTTPException(status_code=409, detail="No page open. POST /api/autofill/open first.")
    page = await session.page()
    try:
        if inp.type == "click" and inp.x is not None and inp.y is not None:
            await page.mouse.click(inp.x, inp.y)
        elif inp.type == "type" and inp.text:
            await page.keyboard.type(inp.text)
        elif inp.type == "key" and inp.key:
            await page.keyboard.press(inp.key)
        elif inp.type == "scroll" and inp.dy is not None:
            await page.mouse.wheel(0, inp.dy)
        else:
            raise HTTPException(status_code=422, detail=f"Invalid interaction: {inp.type}")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Interaction failed: {str(exc)[:150]}")
    return {"ok": True, "url": page.url}


@router.post("/close")
async def close_browser():
    await get_session().close()
    return {"ok": True, "message": "Browser closed."}


@router.get("/status")
async def autofill_status():
    session = get_session()
    profile = store.get_current()
    return {
        "browser_active": session.is_active,
        "record_loaded": profile is not None,
        "record_name": profile.display_name if profile else None,
        "last_scan_fields": len(_last_mappings),
    }
