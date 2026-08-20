from __future__ import annotations

from typing import Any

from order_intake.config import AppConfig, TableMap
from order_intake.models import Resolution, WrittenOrder
from order_intake.smartsuite.fields import values_match


def build_order_payload(config: AppConfig, resolution: Resolution) -> dict[str, Any]:
    orders = config.table("orders")
    extracted = resolution.order
    title = extracted.po_number
    payload: dict[str, Any] = {
        orders.field("title").slug: title,
        orders.field("po_number").slug: extracted.po_number,
        orders.field("customer").slug: resolution.customer.record_id if resolution.customer else None,
    }
    if resolution.contact and orders.has_field("contact"):
        payload[orders.field("contact").slug] = resolution.contact.record_id
    if extracted.order_date and orders.has_field("order_date"):
        payload[orders.field("order_date").slug] = extracted.order_date
    if extracted.ship_to.is_usable() and orders.has_field("ship_address"):
        payload[orders.field("ship_address").slug] = extracted.ship_to
    if orders.has_field("status") and orders.field("status").new_value:
        payload[orders.field("status").slug] = orders.field("status").new_value
    return {key: value for key, value in payload.items() if value is not None}


def build_line_payloads(config: AppConfig, resolution: Resolution, order_id: str) -> list[dict[str, Any]]:
    lines = config.table("lines")
    payloads = []
    for resolved in resolution.lines:
        item = resolved.extracted
        title = item.clin or item.sku or item.nsn or item.description[:40]
        payload: dict[str, Any] = {
            lines.field("title").slug: f"{resolution.order.po_number} {title}".strip(),
            lines.field("order").slug: order_id,
            lines.field("product").slug: resolved.product.record_id,
            lines.field("quantity").slug: item.quantity,
        }
        if item.unit and lines.has_field("unit"):
            payload[lines.field("unit").slug] = item.unit
        if item.unit_price is not None and lines.has_field("unit_price"):
            payload[lines.field("unit_price").slug] = item.unit_price
        if item.clin and lines.has_field("clin"):
            payload[lines.field("clin").slug] = item.clin
        if item.description and lines.has_field("description"):
            payload[lines.field("description").slug] = item.description
        payloads.append(payload)
    return payloads


def confirm_write(
    config: AppConfig,
    resolution: Resolution,
    written: WrittenOrder,
    order_record: dict[str, Any],
    line_records: list[dict[str, Any]],
) -> list[str]:
    mismatches = compare_record(config.table("orders"), build_order_payload(config, resolution), order_record)
    expected_lines = build_line_payloads(config, resolution, written.order_id)
    if len(line_records) != len(expected_lines):
        mismatches.append(
            f"Expected {len(expected_lines)} line records, SmartSuite returned {len(line_records)}."
        )
        return mismatches
    for expected, actual in zip(expected_lines, line_records, strict=True):
        mismatches.extend(compare_record(config.table("lines"), expected, actual))
    return mismatches


def compare_record(table: TableMap, expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    mismatches = []
    slug_to_field = {field.slug: field for field in table.fields.values()}
    for slug, value in expected.items():
        field = slug_to_field.get(slug)
        field_type = field.type if field else "textfield"
        actual_value = actual.get(slug)
        if not values_match(field_type, value, actual_value):
            mismatches.append(
                f"{table.id}.{slug}: wrote {value!r}, read back {actual_value!r}."
            )
    return mismatches
