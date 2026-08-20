from __future__ import annotations

from pathlib import Path

from order_intake.models import Outcome
from order_intake.pipeline import process_pdf
from tests.fakes import FakeSmartSuite

FIXTURES = Path(__file__).parent / "fixtures"


def _write_inbox_pdf(app_config, text: str, name: str = "po.pdf") -> Path:
    app_config.inbox_dir.mkdir(parents=True)
    path = app_config.inbox_dir / name
    path.write_bytes(_minimal_pdf(text))
    return path


def _minimal_pdf(text: str) -> bytes:
    # Enough of a PDF for pypdf to open; extraction tests use extract_from_text directly.
    # Pipeline tests that need parsed fields patch extract_pdf or write real text via extract path.
    return (
        b"%PDF-1.1\n"
        b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
        b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>endobj\n"
        b"4 0 obj<< /Length 0 >>stream\nendstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f \ntrailer<< /Root 1 0 R /Size 5 >>\nstartxref\n0\n%%EOF\n"
    )


def test_blank_pdf_is_quarantined(app_config, monkeypatch) -> None:
    path = _write_inbox_pdf(app_config, "")
    fake = FakeSmartSuite()
    result = process_pdf(app_config, fake, path, commit=True)
    assert result.outcome == Outcome.NEEDS_REVIEW
    assert path.exists() is False
    reviews = list(app_config.review_dir.glob("*/review.json"))
    assert reviews


def test_unique_match_dry_run_does_not_write(app_config, monkeypatch) -> None:
    from order_intake.pdf_extract import extract_from_text

    text = (FIXTURES / "va_ifams_po.txt").read_text(encoding="utf-8")
    monkeypatch.setattr(
        "order_intake.pipeline.extract_pdf",
        lambda path: extract_from_text(text, source_path=str(path)),
    )
    path = _write_inbox_pdf(app_config, text)
    fake = FakeSmartSuite()
    customer = fake.seed(
        "tbl_customers",
        {"title": "VA Medical Center Cleveland", "station": "541", "city": "Cleveland"},
    )
    fake.seed(
        "tbl_contacts",
        {
            "title": "Jane Smith",
            "email": [{"email_address": "jane.smith@va.gov"}],
            "customer": [customer["id"]],
        },
    )
    fake.seed("tbl_products", {"title": "Knee Brace", "nsn": "6515-01-234-5678", "sku": "L1833"})
    fake.seed("tbl_products", {"title": "Collar", "sku": "NC-ASP-VISTA"})

    result = process_pdf(app_config, fake, path, commit=False)
    assert result.outcome == Outcome.RESOLVED
    assert fake.tables.get("tbl_orders", []) == []
    assert path.exists()


def test_commit_creates_confirms_and_files(app_config, monkeypatch) -> None:
    from order_intake.pdf_extract import extract_from_text

    text = (FIXTURES / "va_ifams_po.txt").read_text(encoding="utf-8")
    monkeypatch.setattr(
        "order_intake.pipeline.extract_pdf",
        lambda path: extract_from_text(text, source_path=str(path)),
    )
    path = _write_inbox_pdf(app_config, text)
    fake = FakeSmartSuite()
    customer = fake.seed(
        "tbl_customers",
        {"title": "VA Medical Center Cleveland", "station": "541", "city": "Cleveland"},
    )
    fake.seed(
        "tbl_contacts",
        {
            "title": "Jane Smith",
            "email": [{"email_address": "jane.smith@va.gov"}],
            "customer": [customer["id"]],
        },
    )
    fake.seed("tbl_products", {"title": "Knee Brace", "nsn": "6515-01-234-5678"})
    fake.seed("tbl_products", {"title": "Collar", "sku": "NC-ASP-VISTA"})

    result = process_pdf(app_config, fake, path, commit=True)
    assert result.outcome == Outcome.FILED
    assert result.written is not None
    assert len(result.written.line_ids) == 2
    assert path.exists() is False
    filed = list(app_config.processed_dir.rglob("PO-36C25026P0123.pdf"))
    assert filed
    assert fake.tables["tbl_orders"][0]["po_number"] == "36C25026P0123"
    assert fake.tables["tbl_orders"][0]["customer"] == [customer["id"]]


def test_existing_matching_po_is_filed_without_duplicate(app_config, monkeypatch) -> None:
    from order_intake.pdf_extract import extract_from_text

    text = (FIXTURES / "va_ifams_po.txt").read_text(encoding="utf-8")
    monkeypatch.setattr(
        "order_intake.pipeline.extract_pdf",
        lambda path: extract_from_text(text, source_path=str(path)),
    )
    path = _write_inbox_pdf(app_config, text)
    fake = FakeSmartSuite()
    customer = fake.seed(
        "tbl_customers",
        {"title": "VA Medical Center Cleveland", "station": "541"},
    )
    fake.seed(
        "tbl_contacts",
        {"title": "Jane Smith", "email": [{"email_address": "jane.smith@va.gov"}], "customer": [customer["id"]]},
    )
    fake.seed("tbl_products", {"title": "Knee Brace", "nsn": "6515-01-234-5678"})
    fake.seed("tbl_products", {"title": "Collar", "sku": "NC-ASP-VISTA"})
    existing = fake.seed(
        "tbl_orders",
        {"title": "36C25026P0123", "po_number": "36C25026P0123", "customer": [customer["id"]]},
    )
    fake.seed("tbl_lines", {"title": "1", "order": [existing["id"]], "quantity": "12"})
    fake.seed("tbl_lines", {"title": "2", "order": [existing["id"]], "quantity": "6"})

    result = process_pdf(app_config, fake, path, commit=True)
    assert result.outcome == Outcome.ALREADY_EXISTS
    assert len(fake.tables["tbl_orders"]) == 1


def test_failed_readback_quarantines(app_config, monkeypatch) -> None:
    from order_intake.pdf_extract import extract_from_text

    text = (FIXTURES / "va_ifams_po.txt").read_text(encoding="utf-8")
    monkeypatch.setattr(
        "order_intake.pipeline.extract_pdf",
        lambda path: extract_from_text(text, source_path=str(path)),
    )
    path = _write_inbox_pdf(app_config, text)
    fake = FakeSmartSuite()
    customer = fake.seed(
        "tbl_customers",
        {"title": "VA Medical Center Cleveland", "station": "541"},
    )
    fake.seed(
        "tbl_contacts",
        {"title": "Jane Smith", "email": [{"email_address": "jane.smith@va.gov"}], "customer": [customer["id"]]},
    )
    fake.seed("tbl_products", {"title": "Knee Brace", "nsn": "6515-01-234-5678"})
    fake.seed("tbl_products", {"title": "Collar", "sku": "NC-ASP-VISTA"})
    fake.corrupt_readback = True

    result = process_pdf(app_config, fake, path, commit=True)
    assert result.outcome == Outcome.FAILED
    assert list(app_config.review_dir.glob("*/review.json"))
