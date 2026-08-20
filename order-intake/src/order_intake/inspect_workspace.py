from __future__ import annotations

from typing import Any

from order_intake.smartsuite.client import SmartSuiteClient

PREFERRED_TABLES = {
    "customers": ("customer", "account", "facility", "hospital", "va medical"),
    "contacts": ("contact", "poc"),
    "products": ("product", "item", "catalog", "sku"),
    "orders": ("order", "purchase order", "sales order"),
    "lines": ("line", "order line", "order item", "line item"),
}

PREFERRED_FIELDS = {
    "customers": {
        "name": ("name", "title", "account", "facility"),
        "station": ("station", "facility id", "visn", "site"),
        "address": ("address", "ship"),
        "city": ("city",),
    },
    "contacts": {
        "name": ("name", "title"),
        "email": ("email",),
        "phone": ("phone", "tel"),
        "customer": ("customer", "account", "facility"),
    },
    "products": {
        "name": ("name", "title"),
        "sku": ("sku", "part", "catalog", "item number"),
        "nsn": ("nsn", "national stock"),
    },
    "orders": {
        "title": ("title", "name"),
        "po_number": ("po", "purchase order", "order number"),
        "customer": ("customer", "account", "facility"),
        "contact": ("contact", "poc"),
        "order_date": ("order date", "po date", "award"),
        "ship_address": ("ship", "deliver", "address"),
        "status": ("status",),
    },
    "lines": {
        "title": ("title", "name"),
        "order": ("order",),
        "product": ("product", "item"),
        "quantity": ("qty", "quantity"),
        "unit": ("unit", "uom"),
        "unit_price": ("unit price", "price"),
        "clin": ("clin", "line number"),
        "description": ("description",),
    },
}


def inspect_workspace(client: SmartSuiteClient) -> dict[str, Any]:
    tables = client.list_tables()
    dump = []
    for table in tables:
        fields = []
        for field in table.get("structure") or []:
            fields.append(
                {
                    "label": field.get("label"),
                    "slug": field.get("slug"),
                    "type": field.get("field_type"),
                    "required": bool((field.get("params") or {}).get("required")),
                }
            )
        dump.append(
            {
                "name": table.get("name"),
                "id": table.get("id"),
                "solution": table.get("solution"),
                "primary_field": table.get("primary_field"),
                "fields": fields,
            }
        )
    return {"tables": dump, "suggested_mapping": suggest_mapping(dump)}


def suggest_mapping(tables: list[dict[str, Any]]) -> dict[str, Any]:
    suggested: dict[str, Any] = {}
    for role, names in PREFERRED_TABLES.items():
        table = _best_table(tables, names)
        if table is None:
            continue
        field_map = {}
        for field_name, labels in PREFERRED_FIELDS[role].items():
            match = _best_field(table.get("fields") or [], labels)
            if match:
                field_map[field_name] = {"slug": match["slug"], "type": match["type"]}
        suggested[role] = {"id": table["id"], "name": table["name"], "fields": field_map}
    return suggested


def _best_table(tables: list[dict[str, Any]], names: tuple[str, ...]) -> dict[str, Any] | None:
    scored = []
    for table in tables:
        label = str(table.get("name") or "").lower()
        score = 0
        for index, name in enumerate(names):
            if name == label:
                score += 50
            elif name in label:
                score += 20 - index
        if score:
            scored.append((score, table))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1] if scored else None


def _best_field(fields: list[dict[str, Any]], labels: tuple[str, ...]) -> dict[str, Any] | None:
    scored = []
    for field in fields:
        label = str(field.get("label") or "").lower()
        slug = str(field.get("slug") or "").lower()
        score = 0
        for index, name in enumerate(labels):
            if label == name or slug == name:
                score += 40
            elif name in label or name in slug:
                score += 15 - index
        if score:
            scored.append((score, field))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1] if scored else None
