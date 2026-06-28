"""API-level test: drive the record → open → scan → fill flow over HTTP.

Exercises the FastAPI routers end-to-end through an in-process ASGI client,
with the shared browser session forced to headless mode.
"""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from backend.main import app
from backend.services.datasnap.browser import get_session

DEMO_FORM_URI = (
    Path(__file__).resolve().parent.parent / "frontend" / "prototype" / "demo-form.html"
).as_uri()

RECORD = {
    "personal": {
        "first_name": "María",
        "last_name": "González",
        "email": "maria.gonzalez@example.com",
        "phone": "+1 (555) 010-7788",
    },
    "address": {
        "city": "Austin",
        "state": "Texas",
        "zip_code": "73301",
    },
}


@pytest.mark.asyncio
async def test_api_record_open_scan_fill_flow():
    get_session().headless = True
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Load a record
        resp = await client.post("/api/records", json={"data": RECORD})
        assert resp.status_code == 200, resp.text
        summary = resp.json()
        assert summary["display_name"] == "María González"
        assert summary["field_count"] == 7

        # 2. Open the demo form
        resp = await client.post("/api/autofill/open", json={"url": DEMO_FORM_URI})
        assert resp.status_code == 200, resp.text
        assert resp.json()["ok"] is True

        # 3. Scan + map
        resp = await client.post("/api/autofill/scan")
        assert resp.status_code == 200, resp.text
        scan = resp.json()
        assert scan["total_fields"] >= 11
        assert scan["mapped_fields"] >= 7

        # 4. Fill
        resp = await client.post("/api/autofill/fill", json={})
        assert resp.status_code == 200, resp.text
        fill = resp.json()
        assert fill["attempted"] >= 7
        assert fill["failed"] == 0

        # 5. Status reflects the session
        resp = await client.get("/api/autofill/status")
        status = resp.json()
        assert status["browser_active"] is True
        assert status["record_loaded"] is True

        # 6. Clean up
        resp = await client.post("/api/autofill/close")
        assert resp.json()["ok"] is True
        await client.delete("/api/records")
