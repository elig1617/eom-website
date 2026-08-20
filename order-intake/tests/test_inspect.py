from __future__ import annotations

from order_intake.inspect_workspace import suggest_mapping


def test_suggests_order_tables_from_labels() -> None:
    mapping = suggest_mapping(
        [
            {
                "name": "Customers",
                "id": "c1",
                "fields": [
                    {"label": "Name", "slug": "title", "type": "recordtitlefield"},
                    {"label": "Station", "slug": "sstation", "type": "textfield"},
                ],
            },
            {
                "name": "Orders",
                "id": "o1",
                "fields": [
                    {"label": "PO Number", "slug": "spo", "type": "textfield"},
                    {"label": "Customer", "slug": "scust", "type": "linkedrecordfield"},
                ],
            },
            {
                "name": "Order Lines",
                "id": "l1",
                "fields": [
                    {"label": "Quantity", "slug": "sqty", "type": "numberfield"},
                    {"label": "Product", "slug": "sprod", "type": "linkedrecordfield"},
                ],
            },
        ]
    )
    assert mapping["customers"]["id"] == "c1"
    assert mapping["customers"]["fields"]["station"]["slug"] == "sstation"
    assert mapping["orders"]["fields"]["po_number"]["slug"] == "spo"
    assert mapping["lines"]["fields"]["quantity"]["slug"] == "sqty"
