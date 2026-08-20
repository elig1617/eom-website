from __future__ import annotations

from decimal import Decimal

from order_intake.models import Address
from order_intake.smartsuite.fields import encode_value, values_match


def test_linked_record_is_always_an_array() -> None:
    assert encode_value("linkedrecordfield", "rec123") == ["rec123"]
    assert encode_value("linkedrecordfield", ["a", "b"]) == ["a", "b"]


def test_currency_and_number_are_strings() -> None:
    assert encode_value("currencyfield", Decimal("145.00")) == "145.00"
    assert encode_value("numberfield", Decimal("12")) == "12"


def test_date_normalizes_us_format() -> None:
    encoded = encode_value("datefield", "03/12/2026")
    assert encoded["date"].startswith("2026-03-12")
    assert encoded["include_time"] is False


def test_readback_compares_numbers_and_links() -> None:
    assert values_match("numberfield", Decimal("12"), "12.0")
    assert values_match("linkedrecordfield", "abc", ["abc"])
    assert not values_match("linkedrecordfield", "abc", ["xyz"])


def test_address_readback_ignores_empty_optional_lines() -> None:
    expected = Address(line1="10701 East Boulevard", city="Cleveland", state="OH", postal_code="44106")
    actual = {
        "location_address": "10701 East Boulevard",
        "location_city": "Cleveland",
        "location_state": "OH",
        "location_zip": "44106",
        "sys_root": "10701 East Boulevard, Cleveland, OH 44106, United States",
    }
    assert values_match("addressfield", expected, actual)
