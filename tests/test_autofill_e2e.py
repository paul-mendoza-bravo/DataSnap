"""First end-to-end test of the autofill pipeline.

Parses a sample record, opens the demo intake form in headless Chromium,
scans its fields, maps them against the record, fills them, and verifies
every value actually landed in the right input.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from backend.services.datasnap.field_mapper import FieldMapper
from backend.services.datasnap.field_parser import RecordParser
from backend.services.datasnap.filler import fill_selector
from backend.services.datasnap.scanner import scan_page

DEMO_FORM = Path(__file__).resolve().parent.parent / "frontend" / "prototype" / "demo-form.html"

SAMPLE_RECORD = {
    "personal": {
        "first_name": "María",
        "last_name": "González",
        "email": "maria.gonzalez@example.com",
        "phone": "+1 (555) 010-7788",
        "date_of_birth": "1990-04-12",
    },
    "address": {
        "street_address": "742 Evergreen Terrace",
        "city": "Austin",
        "state": "Texas",
        "zip_code": "73301",
    },
    "employment": {
        "company": "Initech LLC",
    },
}

EXPECTED_KEYS = [
    "first_name", "last_name", "email", "phone", "date_of_birth",
    "street_address", "city", "state", "zip_code", "company",
]


def test_record_parser_captures_arrays_and_deep_nesting():
    """A real tenant record with arrays of objects must be fully preserved —
    nothing dropped, everything parsed locally (no LLM)."""
    record = {
        "activationId": 312779,
        "customerType": "tenant",
        "providers": [
            {"id": "5", "hasAccount": False},
            {
                "id": "group_1769557591824",
                "hasAccount": False,
                "executeContext": {"isGeneric": False, "serviceAddress": "12 Main St"},
            },
        ],
        "tags": ["priority", "new"],
    }

    profile = RecordParser().parse(record)
    by_key = {f.key: f for f in profile.fields}
    sections = {f.section for f in profile.fields}

    # Top-level scalars
    assert by_key["activation_id"].value == "312779"
    assert by_key["customer_type"].value == "tenant"

    # Array of objects → one numbered section per provider, nothing collides
    assert "Provider 1" in sections and "Provider 2" in sections
    assert by_key["providers_1_id"].value == "5"
    assert by_key["providers_2_id"].value == "group_1769557591824"
    assert by_key["providers_1_has_account"].value == "false"  # bool preserved as JSON

    # Deeply nested dict inside an array item is still captured
    assert by_key["providers_2_service_address"].value == "12 Main St"

    # Array of scalars → single joined field
    assert by_key["tags"].value == "priority, new"


def test_record_parser_flattens_and_types():
    profile = RecordParser().parse(SAMPLE_RECORD)
    by_key = {f.key: f for f in profile.fields}

    assert profile.display_name == "María González"
    assert set(EXPECTED_KEYS) <= set(by_key)
    assert by_key["email"].category == "email"
    assert by_key["phone"].category == "phone"
    assert by_key["zip_code"].category == "zip"
    assert by_key["date_of_birth"].category == "date"
    assert by_key["first_name"].section == "Personal"
    assert by_key["city"].section == "Address"


@pytest.mark.asyncio
async def test_fill_demo_form_end_to_end():
    profile = RecordParser().parse(SAMPLE_RECORD)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(DEMO_FORM.as_uri())

        # 1. Scan — every visible input/select on the form is found
        fields = await scan_page(page)
        assert len(fields) >= 11, f"Expected >= 11 fields, scanner found {len(fields)}"

        # 2. Map — every record value lands on its form field
        mappings = FieldMapper().map_fields(fields, profile)
        mapped = {m.profile_key: m for m in mappings if m.profile_key}
        for key in EXPECTED_KEYS:
            assert key in mapped, f"Record field '{key}' was not mapped to any form field"
            assert mapped[key].confidence >= 0.35

        # 3. Fill — every mapped field is filled without errors
        results = []
        for m in mappings:
            if m.profile_key and m.value:
                results.append(await fill_selector(page, m.selector, m.value))
        failures = [r for r in results if not r.ok]
        assert not failures, f"Fill failures: {[(r.selector, r.message) for r in failures]}"

        # 4. Verify — the values are really in the DOM
        assert await page.input_value("#first_name") == "María"
        assert await page.input_value("#last_name") == "González"
        assert await page.input_value("#email") == "maria.gonzalez@example.com"
        assert await page.input_value("#phone") == "+1 (555) 010-7788"
        assert await page.input_value("#dob") == "1990-04-12"
        assert await page.input_value("#street") == "742 Evergreen Terrace"
        assert await page.input_value("#city") == "Austin"
        assert await page.input_value("#state") == "Texas"
        assert await page.input_value("#zip") == "73301"
        assert await page.input_value("#company") == "Initech LLC"

        # The terms checkbox has no record counterpart — it must stay untouched
        assert await page.is_checked("#terms") is False

        await browser.close()
