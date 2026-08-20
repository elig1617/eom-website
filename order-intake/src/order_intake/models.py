from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any


class Outcome(str, Enum):
    EXTRACTED = "extracted"
    NEEDS_REVIEW = "needs_review"
    RESOLVED = "resolved"
    WRITTEN = "written"
    CONFIRMED = "confirmed"
    FILED = "filed"
    ALREADY_EXISTS = "already_exists"
    FAILED = "failed"


@dataclass
class Address:
    line1: str = ""
    line2: str = ""
    city: str = ""
    state: str = ""
    postal_code: str = ""
    country: str = "United States"

    def as_text(self) -> str:
        parts = [self.line1, self.line2, self.city, self.state, self.postal_code]
        return ", ".join(part for part in parts if part)

    def is_usable(self) -> bool:
        return bool(self.line1 and (self.city or self.postal_code))


@dataclass
class ExtractedLine:
    clin: str = ""
    description: str = ""
    sku: str = ""
    nsn: str = ""
    quantity: Decimal | None = None
    unit: str = ""
    unit_price: Decimal | None = None
    amount: Decimal | None = None
    issues: list[str] = field(default_factory=list)

    def product_keys(self) -> list[str]:
        keys = []
        if self.nsn:
            keys.append(("nsn", self.nsn))
        if self.sku:
            keys.append(("sku", self.sku))
        return keys


@dataclass
class ExtractedOrder:
    source_path: str
    po_number: str = ""
    contract_number: str = ""
    requisition: str = ""
    order_date: str = ""
    delivery_date: str = ""
    station: str = ""
    customer_name: str = ""
    ship_to: Address = field(default_factory=Address)
    contact_name: str = ""
    contact_email: str = ""
    contact_phone: str = ""
    lines: list[ExtractedLine] = field(default_factory=list)
    total: Decimal | None = None
    raw_text: str = ""
    issues: list[str] = field(default_factory=list)

    def critical_issues(self) -> list[str]:
        problems = list(self.issues)
        if not self.po_number:
            problems.append("Missing purchase order number.")
        if not self.customer_name and not self.station and not self.ship_to.is_usable():
            problems.append("Missing ship-to / customer identity.")
        if not self.lines:
            problems.append("No line items extracted.")
        for index, line in enumerate(self.lines, start=1):
            problems.extend(f"Line {index}: {issue}" for issue in line.issues)
            if line.quantity is None:
                problems.append(f"Line {index}: missing quantity.")
            if not line.sku and not line.nsn:
                problems.append(f"Line {index}: missing product identifier (SKU/NSN/part).")
        return problems


@dataclass(frozen=True)
class RecordRef:
    table: str
    record_id: str
    title: str
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ResolvedLine:
    extracted: ExtractedLine
    product: RecordRef


@dataclass
class Resolution:
    order: ExtractedOrder
    customer: RecordRef | None = None
    contact: RecordRef | None = None
    lines: list[ResolvedLine] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)

    def ok(self) -> bool:
        return not self.issues and self.customer is not None and bool(self.lines)


@dataclass
class WrittenOrder:
    order_id: str
    line_ids: list[str]
    payload: dict[str, Any]


@dataclass
class JobResult:
    outcome: Outcome
    source_path: str
    message: str
    issues: list[str] = field(default_factory=list)
    extracted: ExtractedOrder | None = None
    resolution: Resolution | None = None
    written: WrittenOrder | None = None
    confirmation_mismatches: list[str] = field(default_factory=list)
    filed_path: str | None = None

    def succeeded(self) -> bool:
        return self.outcome in {Outcome.FILED, Outcome.ALREADY_EXISTS}
