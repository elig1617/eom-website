from __future__ import annotations

from copy import deepcopy
from typing import Any
from uuid import uuid4

from order_intake.config import FieldMap, TableMap
from order_intake.smartsuite.fields import decode_linked_ids, decode_text, encode_value


class FakeSmartSuite:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self.fail_create = False
        self.corrupt_readback = False

    def seed(self, table_id: str, record: dict[str, Any]) -> dict[str, Any]:
        item = deepcopy(record)
        item.setdefault("id", uuid4().hex[:24])
        self.tables.setdefault(table_id, []).append(item)
        return item

    def list_records(
        self,
        table: TableMap,
        filters: list[dict[str, Any]] | None = None,
        operator: str = "and",
        hydrated: bool = True,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        records = list(self.tables.get(table.id, []))
        if not filters:
            return records
        matched = []
        for record in records:
            results = [_matches(record, item) for item in filters]
            ok = all(results) if operator == "and" else any(results)
            if ok:
                matched.append(record)
        return matched

    def find_by_text(self, table: TableMap, field: FieldMap, value: str) -> list[dict[str, Any]]:
        return [
            record
            for record in self.tables.get(table.id, [])
            if decode_text(record.get(field.slug)) == value
        ]

    def find_contains(self, table: TableMap, field: FieldMap, value: str) -> list[dict[str, Any]]:
        needle = value.lower()
        return [
            record
            for record in self.tables.get(table.id, [])
            if needle in decode_text(record.get(field.slug)).lower()
        ]

    def create_record(self, table: TableMap, fields: dict[str, Any]) -> dict[str, Any]:
        if self.fail_create:
            raise RuntimeError("SmartSuite create failed")
        encoded = {slug: _maybe_encode(table, slug, value) for slug, value in fields.items()}
        encoded["id"] = uuid4().hex[:24]
        self.tables.setdefault(table.id, []).append(encoded)
        return deepcopy(encoded)

    def bulk_create_records(self, table: TableMap, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [self.create_record(table, record) for record in records]

    def get_record(self, table: TableMap, record_id: str, hydrated: bool = True) -> dict[str, Any]:
        for record in self.tables.get(table.id, []):
            if record.get("id") == record_id:
                item = deepcopy(record)
                if self.corrupt_readback and "quantity" in item:
                    item["quantity"] = "999"
                return item
        raise KeyError(record_id)


def _maybe_encode(table: TableMap, slug: str, value: Any) -> Any:
    for field in table.fields.values():
        if field.slug == slug:
            return encode_value(field.type, value)
    return value


def _matches(record: dict[str, Any], spec: dict[str, Any]) -> bool:
    field = spec["field"]
    comparison = spec["comparison"]
    value = spec.get("value")
    actual = record.get(field)
    if comparison == "is":
        return decode_text(actual) == str(value)
    if comparison == "contains":
        return str(value).lower() in decode_text(actual).lower()
    if comparison == "has_any_of":
        wanted = {str(item) for item in value}
        return bool(wanted.intersection(decode_linked_ids(actual)))
    raise AssertionError(f"Unsupported fake filter {comparison}")
