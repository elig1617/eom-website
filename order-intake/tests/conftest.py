from __future__ import annotations

from pathlib import Path

import pytest

from order_intake.config import AppConfig, FieldMap, TableMap


FIXTURES = Path(__file__).parent / "fixtures"


def field(slug: str, field_type: str, new_value: str | None = None) -> FieldMap:
    return FieldMap(slug=slug, type=field_type, new_value=new_value)


def sample_tables() -> dict[str, TableMap]:
    return {
        "customers": TableMap(
            "tbl_customers",
            {
                "name": field("title", "recordtitlefield"),
                "station": field("station", "textfield"),
                "city": field("city", "textfield"),
                "address": field("address", "addressfield"),
            },
        ),
        "contacts": TableMap(
            "tbl_contacts",
            {
                "name": field("title", "recordtitlefield"),
                "email": field("email", "emailfield"),
                "phone": field("phone", "phonefield"),
                "customer": field("customer", "linkedrecordfield"),
            },
        ),
        "products": TableMap(
            "tbl_products",
            {
                "name": field("title", "recordtitlefield"),
                "sku": field("sku", "textfield"),
                "nsn": field("nsn", "textfield"),
            },
        ),
        "orders": TableMap(
            "tbl_orders",
            {
                "title": field("title", "recordtitlefield"),
                "po_number": field("po_number", "textfield"),
                "customer": field("customer", "linkedrecordfield"),
                "contact": field("contact", "linkedrecordfield"),
                "order_date": field("order_date", "datefield"),
                "ship_address": field("ship_address", "addressfield"),
                "status": field("status", "statusfield", new_value="backlog"),
            },
        ),
        "lines": TableMap(
            "tbl_lines",
            {
                "title": field("title", "recordtitlefield"),
                "order": field("order", "linkedrecordfield"),
                "product": field("product", "linkedrecordfield"),
                "quantity": field("quantity", "numberfield"),
                "unit": field("unit", "textfield"),
                "unit_price": field("unit_price", "currencyfield"),
                "clin": field("clin", "textfield"),
                "description": field("description", "textfield"),
            },
        ),
    }


@pytest.fixture
def app_config(tmp_path: Path) -> AppConfig:
    return AppConfig(
        inbox_dir=tmp_path / "inbox",
        processed_dir=tmp_path / "processed",
        review_dir=tmp_path / "review",
        require_contact=True,
        base_url="https://app.smartsuite.com/api/v1",
        api_key="test-key",
        account_id="abcd1234",
        tables=sample_tables(),
        source_path=tmp_path / "config.yaml",
    )
