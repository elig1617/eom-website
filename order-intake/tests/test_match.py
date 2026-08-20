from __future__ import annotations

from decimal import Decimal

from order_intake.match import resolve_order
from order_intake.models import Address, ExtractedLine, ExtractedOrder
from tests.fakes import FakeSmartSuite


def _order(**overrides) -> ExtractedOrder:
    data = dict(
        source_path="po.pdf",
        po_number="36C25026P0123",
        station="541",
        customer_name="VA Medical Center Cleveland",
        ship_to=Address(line1="10701 East Boulevard", city="Cleveland", state="OH", postal_code="44106"),
        contact_name="Jane Smith",
        contact_email="jane.smith@va.gov",
        contact_phone="(216) 791-3800",
        lines=[
            ExtractedLine(
                clin="0001",
                description="Knee Brace",
                nsn="6515-01-234-5678",
                quantity=Decimal("12"),
                unit="EA",
                unit_price=Decimal("145.00"),
                amount=Decimal("1740.00"),
            )
        ],
    )
    data.update(overrides)
    return ExtractedOrder(**data)


def _seed_happy_path(fake: FakeSmartSuite) -> None:
    customer = fake.seed(
        "tbl_customers",
        {"title": "VA Medical Center Cleveland", "station": "541", "city": "Cleveland"},
    )
    fake.seed(
        "tbl_contacts",
        {
            "title": "Jane Smith",
            "email": [{"email_address": "jane.smith@va.gov"}],
            "phone": [{"phone_number": "2167913800"}],
            "customer": [customer["id"]],
        },
    )
    fake.seed("tbl_products", {"title": "Knee Brace", "nsn": "6515-01-234-5678", "sku": "L1833"})


def test_resolves_unique_customer_contact_and_product(app_config) -> None:
    fake = FakeSmartSuite()
    _seed_happy_path(fake)
    resolution = resolve_order(fake, app_config, _order())
    assert resolution.ok()
    assert resolution.customer.title == "VA Medical Center Cleveland"
    assert resolution.contact.title == "Jane Smith"
    assert resolution.lines[0].product.title == "Knee Brace"


def test_ambiguous_product_is_rejected(app_config) -> None:
    fake = FakeSmartSuite()
    _seed_happy_path(fake)
    fake.seed("tbl_products", {"title": "Knee Brace - alt pack", "nsn": "6515-01-234-5678"})
    resolution = resolve_order(fake, app_config, _order())
    assert not resolution.ok()
    assert any("Ambiguous product" in issue for issue in resolution.issues)


def test_unknown_sku_is_rejected(app_config) -> None:
    fake = FakeSmartSuite()
    _seed_happy_path(fake)
    order = _order(
        lines=[
            ExtractedLine(
                clin="0001",
                description="Unknown",
                sku="NO-SUCH-SKU",
                quantity=Decimal("1"),
                unit="EA",
                unit_price=Decimal("1.00"),
                amount=Decimal("1.00"),
            )
        ]
    )
    resolution = resolve_order(fake, app_config, order)
    assert not resolution.ok()
    assert any("No product match" in issue for issue in resolution.issues)


def test_missing_contact_is_rejected_when_required(app_config) -> None:
    fake = FakeSmartSuite()
    fake.seed("tbl_customers", {"title": "VA Medical Center Cleveland", "station": "541"})
    fake.seed("tbl_products", {"title": "Knee Brace", "nsn": "6515-01-234-5678"})
    resolution = resolve_order(fake, app_config, _order())
    assert not resolution.ok()
    assert any("contact" in issue.lower() for issue in resolution.issues)
