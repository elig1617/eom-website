from __future__ import annotations

import re
from typing import Any, Protocol

from order_intake.config import AppConfig, FieldMap, TableMap
from order_intake.models import ExtractedLine, ExtractedOrder, RecordRef, Resolution, ResolvedLine
from order_intake.smartsuite.fields import decode_linked_ids, decode_text


class RecordStore(Protocol):
    def list_records(
        self,
        table: TableMap,
        filters: list[dict[str, Any]] | None = None,
        operator: str = "and",
        hydrated: bool = True,
        limit: int = 100,
    ) -> list[dict[str, Any]]: ...

    def find_by_text(self, table: TableMap, field: FieldMap, value: str) -> list[dict[str, Any]]: ...

    def find_contains(self, table: TableMap, field: FieldMap, value: str) -> list[dict[str, Any]]: ...


def resolve_order(store: RecordStore, config: AppConfig, order: ExtractedOrder) -> Resolution:
    resolution = Resolution(order=order)
    issues = list(order.critical_issues())
    if issues:
        resolution.issues = issues
        return resolution

    customer, customer_issues = _resolve_customer(store, config, order)
    resolution.customer = customer
    issues.extend(customer_issues)

    if customer is not None:
        contact, contact_issues = _resolve_contact(store, config, order, customer)
        resolution.contact = contact
        issues.extend(contact_issues)
    elif config.require_contact:
        issues.append("Cannot resolve contact because customer was not uniquely matched.")

    for index, line in enumerate(order.lines, start=1):
        product, product_issues = _resolve_product(store, config, line, index)
        issues.extend(product_issues)
        if product is not None:
            resolution.lines.append(ResolvedLine(extracted=line, product=product))

    if not resolution.lines:
        issues.append("No line items could be uniquely linked to a product record.")

    resolution.issues = issues
    return resolution


def find_existing_order(store: RecordStore, config: AppConfig, po_number: str) -> dict[str, Any] | None:
    orders = config.table("orders")
    matches = store.find_by_text(orders, orders.field("po_number"), po_number)
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError(f"Multiple SmartSuite orders already exist for PO {po_number}.")
    return matches[0]


def _resolve_customer(
    store: RecordStore, config: AppConfig, order: ExtractedOrder
) -> tuple[RecordRef | None, list[str]]:
    customers = config.table("customers")
    candidates: list[dict[str, Any]] = []
    tried: list[str] = []

    if order.station and customers.has_field("station"):
        tried.append(f"station={order.station}")
        candidates = store.find_by_text(customers, customers.field("station"), order.station)
        return _unique(candidates, "customers", "title", tried)

    if order.customer_name:
        tried.append(f"name={order.customer_name}")
        exact = store.find_by_text(customers, customers.field("name"), order.customer_name)
        if exact:
            return _unique(exact, "customers", "title", tried)
        candidates = _filter_normalized(
            store.find_contains(customers, customers.field("name"), _significant_name(order.customer_name)),
            customers.field("name").slug,
            order.customer_name,
        )
        if candidates:
            return _unique(candidates, "customers", "title", tried)

    if order.ship_to.city and customers.has_field("city"):
        tried.append(f"city={order.ship_to.city}")
        city_matches = store.find_by_text(customers, customers.field("city"), order.ship_to.city)
        if order.ship_to.line1:
            city_matches = [
                record
                for record in city_matches
                if _normalize(order.ship_to.line1) in _normalize(decode_text(record.get(customers.field("address").slug if customers.has_field("address") else "title")))
                or _normalize(order.ship_to.line1) in _normalize(decode_text(record.get(customers.field("name").slug)))
            ]
        return _unique(city_matches, "customers", "title", tried)

    return None, [f"No unique customer match ({', '.join(tried) or 'no identity fields'})."]


def _resolve_contact(
    store: RecordStore,
    config: AppConfig,
    order: ExtractedOrder,
    customer: RecordRef,
) -> tuple[RecordRef | None, list[str]]:
    contacts = config.table("contacts")
    pool = store.list_records(contacts)
    scoped = [
        record
        for record in pool
        if customer.record_id in decode_linked_ids(record.get(contacts.field("customer").slug))
    ]
    if not scoped:
        scoped = pool

    if order.contact_email and contacts.has_field("email"):
        matches = [
            record
            for record in scoped
            if _normalize(decode_text(record.get(contacts.field("email").slug))) == _normalize(order.contact_email)
        ]
        ref, issues = _unique(matches, "contacts", "title", [f"email={order.contact_email}"])
        if ref or config.require_contact:
            return ref, issues

    if order.contact_phone and contacts.has_field("phone"):
        matches = [
            record
            for record in scoped
            if _digits(decode_text(record.get(contacts.field("phone").slug))) == _digits(order.contact_phone)
        ]
        if matches:
            return _unique(matches, "contacts", "title", [f"phone={order.contact_phone}"])

    if order.contact_name:
        matches = [
            record
            for record in scoped
            if _normalize(decode_text(record.get(contacts.field("name").slug))) == _normalize(order.contact_name)
        ]
        if matches:
            return _unique(matches, "contacts", "title", [f"name={order.contact_name}"])

    if config.require_contact:
        return None, ["No unique contact match for this customer."]
    return None, []


def _resolve_product(
    store: RecordStore, config: AppConfig, line: ExtractedLine, index: int
) -> tuple[RecordRef | None, list[str]]:
    products = config.table("products")
    if line.nsn and products.has_field("nsn"):
        matches = store.find_by_text(products, products.field("nsn"), line.nsn)
        if not matches:
            compact = line.nsn.replace("-", "")
            matches = [
                record
                for record in store.find_contains(products, products.field("nsn"), compact[:4])
                if _digits(decode_text(record.get(products.field("nsn").slug))) == compact
            ]
        ref, issues = _unique(matches, "products", "title", [f"nsn={line.nsn}"])
        if ref:
            return ref, []
        return None, [f"Line {index}: {issue}" for issue in issues]

    if line.sku and products.has_field("sku"):
        matches = store.find_by_text(products, products.field("sku"), line.sku)
        if not matches:
            matches = [
                record
                for record in store.find_contains(products, products.field("sku"), line.sku)
                if _normalize_sku(decode_text(record.get(products.field("sku").slug))) == _normalize_sku(line.sku)
            ]
        ref, issues = _unique(matches, "products", "title", [f"sku={line.sku}"])
        if ref:
            return ref, []
        return None, [f"Line {index}: {issue}" for issue in issues]

    return None, [f"Line {index}: no SKU or NSN available for product match."]


def _unique(
    records: list[dict[str, Any]],
    table: str,
    title_slug: str,
    tried: list[str],
) -> tuple[RecordRef | None, list[str]]:
    if len(records) == 1:
        record = records[0]
        return (
            RecordRef(
                table=table,
                record_id=str(record["id"]),
                title=decode_text(record.get(title_slug) or record.get("title") or record["id"]),
                raw=record,
            ),
            [],
        )
    if not records:
        return None, [f"No {table[:-1]} match ({', '.join(tried)})."]
    titles = [decode_text(record.get(title_slug) or record.get("title") or record.get("id")) for record in records]
    return None, [f"Ambiguous {table[:-1]} match ({', '.join(tried)}): {', '.join(titles[:5])}."]


def _filter_normalized(records: list[dict[str, Any]], slug: str, expected: str) -> list[dict[str, Any]]:
    wanted = _normalize(expected)
    return [record for record in records if _normalize(decode_text(record.get(slug))) == wanted]


def _significant_name(name: str) -> str:
    tokens = [token for token in re.split(r"\s+", name) if token.lower() not in {"va", "the", "of", "and"}]
    return tokens[0] if tokens else name


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _normalize_sku(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _digits(text: str) -> str:
    return re.sub(r"\D+", "", text)
