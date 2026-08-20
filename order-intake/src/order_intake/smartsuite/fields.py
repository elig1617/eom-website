from __future__ import annotations

from decimal import Decimal
from typing import Any

from order_intake.models import Address


READ_ONLY_TYPES = {
    "autonumberfield",
    "countfield",
    "firstcreatedfield",
    "formulafield",
    "lastupdatedfield",
    "recordidfield",
    "rollupfield",
    "votefield",
}


def encode_value(field_type: str, value: Any) -> Any:
    """Convert a Python value into the JSON shape SmartSuite expects for writes."""
    if value is None:
        return None
    if field_type == "linkedrecordfield":
        if isinstance(value, str):
            return [value]
        return list(value)
    if field_type in {"numberfield", "currencyfield", "percentfield"}:
        if isinstance(value, Decimal):
            return format(value, "f")
        return str(value)
    if field_type == "datefield":
        date = _as_iso_date(value)
        return {"date": date, "include_time": False}
    if field_type == "statusfield":
        return {"value": str(value)}
    if field_type == "addressfield":
        return encode_address(value)
    if field_type == "emailfield":
        if isinstance(value, list):
            return value
        return [{"email_address": str(value), "email_type": "work"}]
    if field_type == "phonefield":
        if isinstance(value, list):
            return value
        return [{"phone_number": str(value), "phone_type": "work"}]
    return value


def encode_address(value: Address | dict[str, Any] | str) -> dict[str, Any]:
    if isinstance(value, Address):
        return {
            "location_address": value.line1,
            "location_address2": value.line2,
            "location_city": value.city,
            "location_state": value.state,
            "location_zip": value.postal_code,
            "location_country": value.country or "United States",
        }
    if isinstance(value, str):
        return {"location_address": value, "location_country": "United States"}
    return value


def decode_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in ("sys_root", "location_address", "email_address", "phone_number", "html", "preview"):
            if value.get(key):
                return str(value[key]).strip()
        first = value.get("first_name", "")
        last = value.get("last_name", "")
        combined = f"{first} {last}".strip()
        if combined:
            return combined
    if isinstance(value, list) and value:
        return decode_text(value[0])
    return str(value).strip()


def decode_linked_ids(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        ids = []
        for item in value:
            if isinstance(item, str):
                ids.append(item)
            elif isinstance(item, dict) and item.get("id"):
                ids.append(str(item["id"]))
        return ids
    if isinstance(value, str):
        return [value]
    return []


def values_match(field_type: str, expected: Any, actual: Any) -> bool:
    if field_type == "linkedrecordfield":
        return sorted(decode_linked_ids(expected)) == sorted(decode_linked_ids(actual))
    if field_type in {"numberfield", "currencyfield", "percentfield"}:
        return _as_decimal(expected) == _as_decimal(actual)
    if field_type == "datefield":
        if not isinstance(expected, dict):
            expected = encode_value("datefield", expected)
        return _date_only(expected) == _date_only(actual)
    if field_type == "statusfield":
        return _status_value(expected) == _status_value(actual)
    if field_type == "addressfield":
        return _addresses_match(expected, actual)
    return _normalize_space(decode_text(expected)) == _normalize_space(decode_text(actual))


def _as_iso_date(value: Any) -> str:
    text = str(value).strip()
    if "T" in text:
        return text if text.endswith("Z") else f"{text}Z"
    month, day, year = _parse_us_or_iso(text)
    return f"{year:04d}-{month:02d}-{day:02d}T00:00:00Z"


def _parse_us_or_iso(text: str) -> tuple[int, int, int]:
    if "-" in text and text[4] == "-":
        year, month, day = text.split("-")[:3]
        return int(month), int(day[:2]), int(year)
    month, day, year = text.replace(".", "/").split("/")[:3]
    year_i = int(year)
    if year_i < 100:
        year_i += 2000
    return int(month), int(day), year_i


def _as_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, dict):
        value = value.get("value", value)
    text = str(value).replace("$", "").replace(",", "").strip()
    return Decimal(text)


def _date_only(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("date") or value.get("from_date", {}).get("date") or ""
    text = str(value)
    return text[:10]


def _status_value(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("value", "")).strip()
    return str(value).strip()


def _addresses_match(expected: Any, actual: Any) -> bool:
    exp = encode_address(expected) if not (isinstance(expected, dict) and "location_address" in expected) else expected
    act = actual if isinstance(actual, dict) else {}
    keys = ("location_address", "location_address2", "location_city", "location_state", "location_zip")
    for key in keys:
        wanted = str(exp.get(key) or "").strip()
        if not wanted:
            continue
        if _normalize_space(wanted) != _normalize_space(str(act.get(key) or "")):
            return False
    return True


def _normalize_space(text: str) -> str:
    return " ".join(text.lower().split())
