from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pypdf import PdfReader

from order_intake.models import Address, ExtractedLine, ExtractedOrder

PO_NUMBER_RE = re.compile(
    r"(?:order\s*(?:number|#)|purchase\s*order(?:\s*(?:number|#))?|"
    r"p\.?o\.?\s*(?:number|#)?)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-]{5,})",
    re.IGNORECASE,
)
VA_PIIN_RE = re.compile(r"\b(\d{2}[A-Z]\d{3}\d{2}[A-Z]\d{4,})\b")
CONTRACT_RE = re.compile(
    r"(?:contract(?:\s*(?:number|#))?)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-]{5,})",
    re.IGNORECASE,
)
REQUISITION_RE = re.compile(
    r"(?:requisition(?:\s*(?:number|#))?|req(?:uisition)?\s*(?:number|#)?)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-]{4,})",
    re.IGNORECASE,
)
DATE_RE = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b")
STATION_RE = re.compile(r"(?:station(?:\s*(?:number|#|id))?|facility\s*id)\s*[:#]?\s*(\d{3})\b", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
PHONE_RE = re.compile(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}")
NSN_RE = re.compile(r"\b(\d{4}-\d{2}-\d{3}-\d{4})\b")
MONEY_RE = re.compile(r"\$?\s*([\d,]+\.\d{2})\b")
TOTAL_RE = re.compile(
    r"(?:total(?:\s*award)?\s*amount|grand\s*total|order\s*total)\s*[:$]*\s*\$?\s*([\d,]+\.\d{2})",
    re.IGNORECASE,
)

# CLIN  desc  identifier  qty  unit  unit_price  amount
LINE_ROW_RE = re.compile(
    r"^(?P<clin>\d{4})\s+"
    r"(?P<desc>.+?)\s+"
    r"(?P<ident>[A-Z0-9][A-Z0-9.\-]{2,})\s+"
    r"(?P<qty>\d+(?:\.\d+)?)\s+"
    r"(?P<unit>EA|BX|CS|PK|PR|SE|UN|HR|MO)\s+"
    r"(?P<price>[\d,]+\.\d{2})\s+"
    r"(?P<amount>[\d,]+\.\d{2})\s*$",
    re.IGNORECASE,
)

BLOCK_LABELS = {
    "deliver_to": re.compile(r"(?:15\.\s*)?(?:deliver\s*to|ship\s*to|shipped\s*to)\b", re.IGNORECASE),
    "issued_by": re.compile(r"(?:9\.\s*)?issued\s*by\b", re.IGNORECASE),
    "contractor": re.compile(r"(?:17a?\.\s*)?contractor", re.IGNORECASE),
    "payment": re.compile(r"(?:18a?\.\s*)?payment\s+will\s+be\s+made", re.IGNORECASE),
    "schedule": re.compile(r"(?:schedule\s+of\s+supplies|item\s+number|19\.\s*item)", re.IGNORECASE),
    "contact": re.compile(
        r"(?:point\s+of\s+contact|purchasing\s+agent|poc\s*/\s*contact|poc|contact)\b",
        re.IGNORECASE,
    ),
}


def extract_pdf(path: str | Path) -> ExtractedOrder:
    pdf_path = Path(path)
    text = read_pdf_text(pdf_path)
    order = extract_from_text(text, source_path=str(pdf_path))
    if not text.strip():
        order.issues.append("PDF has no extractable text. Scanned files need OCR before they can be trusted.")
    return order


def read_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages)


def extract_from_text(text: str, source_path: str = "") -> ExtractedOrder:
    normalized = _normalize_text(text)
    order = ExtractedOrder(source_path=source_path, raw_text=normalized)
    order.po_number = _first(PO_NUMBER_RE, normalized) or _first(VA_PIIN_RE, normalized)
    order.contract_number = _first(CONTRACT_RE, normalized)
    order.requisition = _first(REQUISITION_RE, normalized)
    order.order_date = _labeled_date(normalized, ("order date", "award/effective", "award date", "3. award"))
    order.delivery_date = _labeled_date(normalized, ("delivery date", "required delivery", "deliver by"))
    order.station = _first(STATION_RE, normalized)
    order.contact_email = _first(EMAIL_RE, normalized)
    order.contact_phone = _first(PHONE_RE, normalized)
    order.total = _as_money(_first(TOTAL_RE, normalized))

    ship_block = _section_after(normalized, BLOCK_LABELS["deliver_to"], stop_labels=("issued_by", "contractor", "payment", "schedule", "contact"))
    if ship_block:
        order.customer_name, order.ship_to = _parse_address_block(ship_block)
        if not order.station:
            station_in_block = _first(STATION_RE, ship_block)
            if station_in_block:
                order.station = station_in_block

    if not order.customer_name:
        issued = _section_after(normalized, BLOCK_LABELS["issued_by"], stop_labels=("deliver_to", "contractor", "payment", "schedule"))
        if issued:
            order.customer_name, fallback = _parse_address_block(issued)
            if not order.ship_to.is_usable():
                order.ship_to = fallback

    contact_block = _section_after(normalized, BLOCK_LABELS["contact"], stop_labels=("schedule", "issued_by", "payment"))
    if contact_block:
        order.contact_name = _contact_name(contact_block)
        order.contact_email = order.contact_email or _first(EMAIL_RE, contact_block)
        order.contact_phone = order.contact_phone or _first(PHONE_RE, contact_block)

    order.lines = _extract_lines(normalized)
    _validate_totals(order)
    return order


def _extract_lines(text: str) -> list[ExtractedLine]:
    lines: list[ExtractedLine] = []
    for raw_line in text.splitlines():
        match = LINE_ROW_RE.match(raw_line.strip())
        if not match:
            continue
        ident = match.group("ident")
        nsn_match = NSN_RE.search(raw_line)
        nsn = nsn_match.group(1) if nsn_match else ""
        sku = "" if nsn and ident == nsn else ident
        quantity = _as_decimal(match.group("qty"))
        unit_price = _as_money(match.group("price"))
        amount = _as_money(match.group("amount"))
        line = ExtractedLine(
            clin=match.group("clin"),
            description=re.sub(r"\s+", " ", match.group("desc")).strip(" ,"),
            sku=sku,
            nsn=nsn or "",
            quantity=quantity,
            unit=match.group("unit").upper(),
            unit_price=unit_price,
            amount=amount,
        )
        if quantity is not None and unit_price is not None and amount is not None:
            expected = (quantity * unit_price).quantize(Decimal("0.01"))
            if expected != amount:
                line.issues.append(
                    f"Quantity × unit price ({expected}) does not equal line amount ({amount})."
                )
        lines.append(line)
    if lines:
        return lines
    return _extract_labeled_lines(text)


def _extract_labeled_lines(text: str) -> list[ExtractedLine]:
    chunks = re.split(r"\n(?=(?:clin|item(?:\s*number)?|line(?:\s*item)?)\s*[:#]?\s*\d+)", text, flags=re.IGNORECASE)
    lines: list[ExtractedLine] = []
    for chunk in chunks:
        if not re.match(r"(?:clin|item(?:\s*number)?|line(?:\s*item)?)\s*[:#]?\s*\d+", chunk, re.IGNORECASE):
            continue
        line = ExtractedLine(
            clin=_labeled(chunk, r"(?:clin|item(?:\s*number)?|line(?:\s*item)?)\s*[:#]?\s*(\d{1,4})"),
            description=_labeled(chunk, r"(?:description|item\s*name)\s*[:#]?\s*(.+)"),
            sku=_labeled(chunk, r"(?:part(?:\s*number)?|sku|catalog(?:\s*number)?|mfr(?:\s*part)?)\s*[:#]?\s*([A-Z0-9][A-Z0-9.\-]{1,})"),
            nsn=_first(NSN_RE, chunk) or "",
            quantity=_as_decimal(_labeled(chunk, r"(?:qty|quantity)\s*[:#]?\s*([\d,]+(?:\.\d+)?)")),
            unit=_labeled(chunk, r"(?:unit(?:\s*of\s*measure)?|uom)\s*[:#]?\s*([A-Z]{1,4})") or "",
            unit_price=_as_money(_labeled(chunk, r"(?:unit\s*price)\s*[:#$]*\s*([\d,]+\.\d{2})")),
            amount=_as_money(_labeled(chunk, r"(?:amount|extended|line\s*total)\s*[:#$]*\s*([\d,]+\.\d{2})")),
        )
        if line.description or line.sku or line.nsn or line.quantity is not None:
            lines.append(line)
    return lines


def _validate_totals(order: ExtractedOrder) -> None:
    priced = [line.amount for line in order.lines if line.amount is not None]
    if order.total is not None and priced and len(priced) == len(order.lines):
        summed = sum(priced, Decimal("0.00"))
        if summed != order.total:
            order.issues.append(
                f"Sum of line amounts ({summed}) does not equal order total ({order.total})."
            )


def _parse_address_block(block: str) -> tuple[str, Address]:
    rows = [re.sub(r"\s+", " ", row).strip(" :,") for row in block.splitlines()]
    rows = [row for row in rows if row and re.search(r"[A-Za-z]", row)]
    rows = [row for row in rows if not BLOCK_LABELS["deliver_to"].search(row)]
    rows = [row for row in rows if not re.match(r"^(code|facility code)\b", row, re.IGNORECASE)]
    name = ""
    usable = []
    for row in rows:
        if re.match(r"^(poc|phone|email|tel|fax|station)\b", row, re.IGNORECASE):
            continue
        if EMAIL_RE.search(row) or PHONE_RE.search(row):
            continue
        usable.append(row)
    if usable:
        name = usable[0]
    address = Address()
    city_row = next((row for row in usable if _CITY_STATE_ZIP.search(row)), "")
    if city_row:
        match = _CITY_STATE_ZIP.search(city_row)
        address.city = match.group("city").strip(" ,")
        address.state = match.group("state")
        address.postal_code = match.group("zip")
    street_rows = [row for row in usable[1:] if row != city_row]
    if street_rows:
        address.line1 = street_rows[0]
        if len(street_rows) > 1:
            address.line2 = street_rows[1]
    return name, address


_CITY_STATE_ZIP = re.compile(
    r"(?P<city>[A-Za-z .'-]+),\s*(?P<state>[A-Z]{2})\s+(?P<zip>\d{5}(?:-\d{4})?)"
)


def _contact_name(block: str) -> str:
    for row in block.splitlines():
        cleaned = re.sub(r"\s+", " ", row).strip(" :/")
        if not cleaned:
            continue
        if BLOCK_LABELS["contact"].fullmatch(cleaned):
            continue
        if EMAIL_RE.search(cleaned) or PHONE_RE.search(cleaned):
            continue
        if re.match(r"^(purchasing agent|contracting|phone|email|tel)\b", cleaned, re.IGNORECASE):
            continue
        if not re.search(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}", cleaned):
            continue
        return cleaned
    return ""


def _section_after(text: str, start: re.Pattern[str], stop_labels: tuple[str, ...]) -> str:
    match = start.search(text)
    if not match:
        return ""
    rest = text[match.end() :]
    stop_at = len(rest)
    for name in stop_labels:
        stopper = BLOCK_LABELS[name].search(rest)
        if stopper:
            stop_at = min(stop_at, stopper.start())
    return rest[:stop_at].strip()


def _labeled_date(text: str, labels: tuple[str, ...]) -> str:
    for label in labels:
        match = re.search(rf"{re.escape(label)}\s*[:#]?\s*{DATE_RE.pattern}", text, re.IGNORECASE)
        if match:
            return DATE_RE.search(match.group(0)).group(1)
    return ""


def _labeled(text: str, pattern: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1).strip() if match else ""


def _first(pattern: re.Pattern[str], text: str) -> str:
    match = pattern.search(text)
    if not match:
        return ""
    if match.lastindex:
        return match.group(1).strip()
    return match.group(0).strip()


def _as_money(text: str | None) -> Decimal | None:
    if not text:
        return None
    return _as_decimal(text.replace("$", ""))


def _as_decimal(text: str | None) -> Decimal | None:
    if not text:
        return None
    try:
        return Decimal(text.replace(",", "").strip())
    except (InvalidOperation, AttributeError):
        return None


def _normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ")
    return "\n".join(line.rstrip() for line in text.splitlines())
