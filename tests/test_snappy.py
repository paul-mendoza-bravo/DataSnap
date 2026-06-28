"""Unit tests for Snappy, the local natural-language mapping interpreter.

These run with no browser and no network — Snappy is pure local logic.
"""
from __future__ import annotations

from backend.services.datasnap.field_mapper import FieldMapping
from backend.services.datasnap.field_parser import RecordParser
from backend.services.datasnap.snappy import interpret


def _mappings() -> list[FieldMapping]:
    return [
        FieldMapping(selector="#u", field_label="Username", section_label="Sign in",
                     profile_key="first_name", profile_label="First Name",
                     value="Paul", confidence=0.5, needs_review=True),
        FieldMapping(selector="#e", field_label="Email Address", section_label="Contact",
                     profile_key="email", profile_label="Email",
                     value="paul@mail.com", confidence=1.0, needs_review=False),
        FieldMapping(selector="#p", field_label="Cell Phone", section_label="Contact",
                     field_type="tel", profile_key=None, value="", confidence=0.2),
        FieldMapping(selector="#c", field_label="City", section_label="Address",
                     profile_key="city", profile_label="City",
                     value="Tampa", confidence=1.0, needs_review=False),
    ]


def _profile():
    return RecordParser().parse({
        "first_name": "Paul",
        "last_name": "Mendoza",
        "email": "paul@mail.com",
        "phone": "+1 555 0100",
        "city": "Tampa",
    })


def _by_selector(result, selector):
    return [a for a in result.actions if a.selector == selector]


def test_empty_and_no_scan():
    assert interpret("", _mappings()).actions == []
    res = interpret("rellena todo", [])
    assert res.actions == [] and res.fill is False


def test_set_explicit_value():
    res = interpret("cambia ciudad a Austin", _mappings())
    acts = _by_selector(res, "#c")
    assert acts and acts[0].op == "set_value" and acts[0].value == "Austin"


def test_set_value_english_with():
    res = interpret("set email with new@mail.com", _mappings())
    acts = _by_selector(res, "#e")
    assert acts and acts[0].value == "new@mail.com"


def test_use_my_record_value_for_field():
    res = interpret("pon mi email en usuario", _mappings(), _profile())
    acts = _by_selector(res, "#u")
    assert acts and acts[0].op == "set_value" and acts[0].value == "paul@mail.com"


def test_skip_field_spanish_accent():
    res = interpret("salta el teléfono", _mappings())
    acts = _by_selector(res, "#p")
    assert acts and acts[0].op == "skip"


def test_include_field():
    res = interpret("incluye apellido", _mappings(), _profile())
    # "apellido" → Last Name; no scanned Last Name field, so nothing matches.
    # Use a field that exists instead:
    res = interpret("incluye ciudad", _mappings())
    acts = _by_selector(res, "#c")
    assert acts and acts[0].op == "include"


def test_clear_field():
    res = interpret("borra el email", _mappings())
    acts = _by_selector(res, "#e")
    assert acts and acts[0].op == "set_value" and acts[0].value == ""


def test_fill_all_triggers_fill():
    res = interpret("rellena todo", _mappings())
    assert res.fill is True
    # only matched-with-value fields are included
    selectors = {a.selector for a in res.actions}
    assert selectors == {"#u", "#e", "#c"}


def test_fill_specific_field():
    res = interpret("rellena el email", _mappings())
    assert res.fill is True
    assert any(a.selector == "#e" and a.op == "include" for a in res.actions)


def test_inverted_spanish_phrasing():
    res = interpret("en donde va city pon Pijipana", _mappings())
    acts = _by_selector(res, "#c")
    assert acts and acts[0].op == "set_value" and acts[0].value == "Pijipana"


def test_reversed_value_field_order():
    res = interpret("pon Miami en city", _mappings())
    acts = _by_selector(res, "#c")
    assert acts and acts[0].op == "set_value" and acts[0].value == "Miami"


def test_unknown_command_is_helpful():
    res = interpret("haz un sandwich", _mappings())
    assert res.actions == [] and res.fill is False
    assert "prueba" in res.reply.lower() or "entend" in res.reply.lower()
