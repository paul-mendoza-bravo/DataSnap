"""Tests for the local 'paste text → record' parser (no LLM)."""
from __future__ import annotations

from backend.services.datasnap.field_parser import RecordParser
from backend.services.datasnap.text_record import text_to_record

PASTED = """Customer Information
Credentials
Email: iplayflute2005@icloud.com
Phone Number: 8603875686
Password: dreamteam4
Username: 21verbeks

Personal Info
Date Of Birth: August 5, 2003
First Name: Sophie
Last Name: Verbeke
SSN: 669205068
Lease Start Date: July 20, 2026

Service Address
City: Madison
State: WI
Street Address: 822 E Washington Ave Apt 716
Unit: 716
Zip Code: 53703

Secure Checkout
Card Name: Sophie Verbeke
Card Number: 4179031260031978
Expiration Date: October 1, 2030 at 5:00 AM
Cvc: 943
Zip Code: 53703
"""


def test_fields_land_under_their_sections():
    rec = text_to_record(PASTED)
    assert rec["credentials"]["email"] == "iplayflute2005@icloud.com"
    assert rec["personal_info"]["first_name"] == "Sophie"
    assert rec["personal_info"]["ssn"] == "669205068"
    assert rec["service_address"]["street_address"] == "822 E Washington Ave Apt 716"


def test_value_keeps_inner_colons():
    rec = text_to_record(PASTED)
    assert rec["secure_checkout"]["expiration_date"] == "October 1, 2030 at 5:00 AM"


def test_same_key_in_two_sections_is_preserved():
    rec = text_to_record(PASTED)
    # Zip Code appears under both Service Address and Secure Checkout
    assert rec["service_address"]["zip_code"] == "53703"
    assert rec["secure_checkout"]["zip_code"] == "53703"


def test_empty_parent_header_is_dropped():
    rec = text_to_record(PASTED)
    # "Customer Information" had no direct fields (Credentials follows it)
    assert "customer_information" not in rec


def test_feeds_into_record_parser_and_flags_sensitive():
    rec = text_to_record(PASTED)
    profile = RecordParser().parse(rec)
    by_key = {(f.section, f.key): f for f in profile.fields}
    # SSN and card number should be flagged sensitive by the record parser
    ssn = next(f for f in profile.fields if f.key == "ssn")
    card = next(f for f in profile.fields if "card_number" in f.key)
    assert ssn.sensitive and card.sensitive
    assert profile.display_name == "Sophie Verbeke"


def test_garbage_text_returns_empty():
    assert text_to_record("just some words with no key value pairs") == {}
