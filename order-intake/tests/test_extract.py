from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from order_intake.pdf_extract import extract_from_text

FIXTURES = Path(__file__).parent / "fixtures"


def test_extracts_ifams_style_va_purchase_order() -> None:
    text = (FIXTURES / "va_ifams_po.txt").read_text(encoding="utf-8")
    order = extract_from_text(text, source_path="va_ifams_po.txt")

    assert order.po_number == "36C25026P0123"
    assert order.contract_number.startswith("36C250")
    assert order.order_date == "03/12/2026"
    assert order.station == "541"
    assert order.customer_name == "VA Medical Center Cleveland"
    assert order.ship_to.line1 == "10701 East Boulevard"
    assert order.ship_to.city == "Cleveland"
    assert order.ship_to.state == "OH"
    assert order.ship_to.postal_code == "44106"
    assert order.contact_name == "Jane Smith"
    assert order.contact_email == "jane.smith@va.gov"
    assert order.contact_phone == "(216) 791-3800"
    assert order.total == Decimal("2277.00")
    assert len(order.lines) == 2
    assert order.lines[0].nsn == "6515-01-234-5678"
    assert order.lines[0].quantity == Decimal("12")
    assert order.lines[0].unit_price == Decimal("145.00")
    assert order.lines[1].sku == "NC-ASP-VISTA"
    assert order.lines[1].quantity == Decimal("6")
    assert order.critical_issues() == []


def test_extracts_labeled_line_items() -> None:
    text = (FIXTURES / "labeled_lines_po.txt").read_text(encoding="utf-8")
    order = extract_from_text(text)

    assert order.po_number == "36C54126P0099"
    assert order.station == "620"
    assert order.customer_name == "VA Hudson Valley Health Care"
    assert [line.sku for line in order.lines] == ["WB-TALL-01", "WB-LINER"]
    assert [line.quantity for line in order.lines] == [Decimal("4"), Decimal("8")]
    assert order.critical_issues() == []


def test_flags_quantity_times_price_mismatch() -> None:
    text = """
    Order Number: 36C25026P0999
    Deliver To:
    VA Medical Center Cleveland
    10701 East Boulevard
    Cleveland, OH 44106

    0001  Knee Brace  BRACE-1  2  EA    10.00      50.00
    """
    order = extract_from_text(text)
    assert order.lines[0].issues
    assert "does not equal line amount" in order.lines[0].issues[0]
    assert any("Line 1" in issue for issue in order.critical_issues())


def test_flags_missing_product_identifier() -> None:
    text = """
    Purchase Order: 36C25026P0888
    Ship To:
    Some VA Hospital
    1 Main Street
    Cleveland, OH 44106

    0001  Mystery item with no catalog id   3  EA    10.00       30.00
    """
    order = extract_from_text(text)
    assert not order.lines
    issues = order.critical_issues()
    assert any("No line items" in issue or "product identifier" in issue for issue in issues)


def test_requires_po_and_ship_to() -> None:
    order = extract_from_text("This PDF is a cover letter with no order data.")
    issues = order.critical_issues()
    assert any("purchase order number" in issue for issue in issues)
    assert any("ship-to" in issue for issue in issues)
