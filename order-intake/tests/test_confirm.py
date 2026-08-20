from __future__ import annotations

from decimal import Decimal

from order_intake.confirm import build_line_payloads, build_order_payload, confirm_write
from order_intake.match import resolve_order
from order_intake.models import Address, ExtractedLine, ExtractedOrder, WrittenOrder
from tests.fakes import FakeSmartSuite


def _ready(app_config):
    fake = FakeSmartSuite()
    customer = fake.seed("tbl_customers", {"title": "VAMC Cleveland", "station": "541"})
    contact = fake.seed(
        "tbl_contacts",
        {"title": "Jane Smith", "email": [{"email_address": "jane.smith@va.gov"}], "customer": [customer["id"]]},
    )
    product = fake.seed("tbl_products", {"title": "Brace", "nsn": "6515-01-234-5678"})
    order = ExtractedOrder(
        source_path="po.pdf",
        po_number="36C25026P0123",
        station="541",
        customer_name="VAMC Cleveland",
        order_date="03/12/2026",
        ship_to=Address(line1="10701 East Boulevard", city="Cleveland", state="OH", postal_code="44106"),
        contact_email="jane.smith@va.gov",
        lines=[
            ExtractedLine(
                clin="0001",
                description="Brace",
                nsn="6515-01-234-5678",
                quantity=Decimal("12"),
                unit="EA",
                unit_price=Decimal("145.00"),
                amount=Decimal("1740.00"),
            )
        ],
    )
    resolution = resolve_order(fake, app_config, order)
    assert resolution.ok()
    return fake, customer, contact, product, resolution


def test_payloads_use_record_ids_not_names(app_config) -> None:
    _fake, customer, contact, product, resolution = _ready(app_config)
    order_payload = build_order_payload(app_config, resolution)
    assert order_payload["po_number"] == "36C25026P0123"
    assert order_payload["customer"] == customer["id"]
    assert order_payload["contact"] == contact["id"]
    lines = build_line_payloads(app_config, resolution, "order1")
    assert lines[0]["product"] == product["id"]
    assert lines[0]["quantity"] == Decimal("12")


def test_confirm_write_detects_quantity_drift(app_config) -> None:
    fake, _customer, _contact, _product, resolution = _ready(app_config)
    created = fake.create_record(app_config.table("orders"), build_order_payload(app_config, resolution))
    lines = fake.bulk_create_records(
        app_config.table("lines"),
        build_line_payloads(app_config, resolution, created["id"]),
    )
    written = WrittenOrder(order_id=created["id"], line_ids=[lines[0]["id"]], payload=created)
    good = confirm_write(
        app_config,
        resolution,
        written,
        fake.get_record(app_config.table("orders"), created["id"]),
        [fake.get_record(app_config.table("lines"), lines[0]["id"])],
    )
    assert good == []

    fake.corrupt_readback = True
    bad = confirm_write(
        app_config,
        resolution,
        written,
        fake.get_record(app_config.table("orders"), created["id"]),
        [fake.get_record(app_config.table("lines"), lines[0]["id"])],
    )
    assert any("quantity" in item for item in bad)
