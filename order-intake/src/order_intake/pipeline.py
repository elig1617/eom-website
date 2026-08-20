from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from order_intake import filing
from order_intake.config import AppConfig
from order_intake.confirm import build_line_payloads, build_order_payload, confirm_write
from order_intake.match import find_existing_order, resolve_order
from order_intake.models import JobResult, Outcome, WrittenOrder
from order_intake.pdf_extract import extract_pdf
from order_intake.smartsuite.client import SmartSuiteClient
from order_intake.smartsuite.fields import decode_linked_ids


def process_inbox(config: AppConfig, client: SmartSuiteClient, *, commit: bool = False) -> list[JobResult]:
    inbox = config.inbox_dir
    inbox.mkdir(parents=True, exist_ok=True)
    config.processed_dir.mkdir(parents=True, exist_ok=True)
    config.review_dir.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(path for path in inbox.iterdir() if path.is_file() and path.suffix.lower() == ".pdf")
    return [process_pdf(config, client, pdf, commit=commit) for pdf in pdfs]


def process_pdf(
    config: AppConfig,
    client: SmartSuiteClient,
    pdf_path: str | Path,
    *,
    commit: bool = False,
) -> JobResult:
    source = Path(pdf_path)
    try:
        extracted = extract_pdf(source)
    except Exception as exc:  # noqa: BLE001 - a bad PDF must not stop the inbox
        return _review(
            config,
            source,
            JobResult(
                outcome=Outcome.NEEDS_REVIEW,
                source_path=str(source),
                message=f"Could not read PDF: {exc}",
                issues=[str(exc)],
            ),
        )
    if extracted.critical_issues():
        return _review(
            config,
            source,
            JobResult(
                outcome=Outcome.NEEDS_REVIEW,
                source_path=str(source),
                message="Extraction was incomplete or internally inconsistent.",
                issues=extracted.critical_issues(),
                extracted=extracted,
            ),
        )

    try:
        existing = find_existing_order(client, config, extracted.po_number)
    except ValueError as exc:
        return _review(
            config,
            source,
            JobResult(
                outcome=Outcome.NEEDS_REVIEW,
                source_path=str(source),
                message=str(exc),
                issues=[str(exc)],
                extracted=extracted,
            ),
        )

    resolution = resolve_order(client, config, extracted)
    if not resolution.ok():
        return _review(
            config,
            source,
            JobResult(
                outcome=Outcome.NEEDS_REVIEW,
                source_path=str(source),
                message="Could not uniquely match customer, contact, or products.",
                issues=resolution.issues,
                extracted=extracted,
                resolution=resolution,
            ),
        )

    if existing is not None:
        existing_issues = _existing_order_conflicts(config, resolution, existing, client)
        if existing_issues:
            return _review(
                config,
                source,
                JobResult(
                    outcome=Outcome.NEEDS_REVIEW,
                    source_path=str(source),
                    message="PO already exists in SmartSuite but does not match this PDF.",
                    issues=existing_issues,
                    extracted=extracted,
                    resolution=resolution,
                ),
            )
        filed = filing.move_to_processed(source, config.processed_dir, extracted.po_number)
        filing.write_sidecar(
            filed,
            {"outcome": Outcome.ALREADY_EXISTS.value, "order_id": existing.get("id"), "po_number": extracted.po_number},
        )
        return JobResult(
            outcome=Outcome.ALREADY_EXISTS,
            source_path=str(source),
            message=f"PO {extracted.po_number} already exists as {existing.get('id')}; PDF filed.",
            extracted=extracted,
            resolution=resolution,
            filed_path=str(filed),
        )

    if not commit:
        return JobResult(
            outcome=Outcome.RESOLVED,
            source_path=str(source),
            message=(
                f"Ready to create PO {extracted.po_number} for {resolution.customer.title} "
                f"with {len(resolution.lines)} line(s). Re-run with --commit to write."
            ),
            extracted=extracted,
            resolution=resolution,
        )

    try:
        order_record = client.create_record(config.table("orders"), build_order_payload(config, resolution))
        order_id = str(order_record["id"])
        line_records = client.bulk_create_records(
            config.table("lines"),
            build_line_payloads(config, resolution, order_id),
        )
        written = WrittenOrder(
            order_id=order_id,
            line_ids=[str(record["id"]) for record in line_records],
            payload=order_record,
        )
        fetched_order = client.get_record(config.table("orders"), order_id)
        fetched_lines = [client.get_record(config.table("lines"), line_id) for line_id in written.line_ids]
        mismatches = confirm_write(config, resolution, written, fetched_order, fetched_lines)
    except Exception as exc:  # noqa: BLE001 - surface any write/read failure for quarantine
        return _review(
            config,
            source,
            JobResult(
                outcome=Outcome.FAILED,
                source_path=str(source),
                message=f"SmartSuite write or confirmation failed: {exc}",
                issues=[str(exc)],
                extracted=extracted,
                resolution=resolution,
            ),
        )

    if mismatches:
        return _review(
            config,
            source,
            JobResult(
                outcome=Outcome.FAILED,
                source_path=str(source),
                message="SmartSuite accepted the write but read-back did not match.",
                issues=mismatches,
                extracted=extracted,
                resolution=resolution,
                written=written,
                confirmation_mismatches=mismatches,
            ),
        )

    filed = filing.move_to_processed(source, config.processed_dir, extracted.po_number)
    filing.write_sidecar(
        filed,
        {
            "outcome": Outcome.FILED.value,
            "order_id": written.order_id,
            "line_ids": written.line_ids,
            "po_number": extracted.po_number,
        },
    )
    return JobResult(
        outcome=Outcome.FILED,
        source_path=str(source),
        message=f"Created and confirmed SmartSuite order {written.order_id}; PDF filed.",
        extracted=extracted,
        resolution=resolution,
        written=written,
        filed_path=str(filed),
    )


def _existing_order_conflicts(
    config: AppConfig,
    resolution: Resolution,
    existing: dict[str, Any],
    client: SmartSuiteClient,
) -> list[str]:
    issues = []
    orders = config.table("orders")
    if resolution.customer:
        linked = decode_linked_ids(existing.get(orders.field("customer").slug))
        if resolution.customer.record_id not in linked:
            issues.append("Existing order is linked to a different customer.")
    lines = client.list_records(
        config.table("lines"),
        filters=[
            {
                "field": config.table("lines").field("order").slug,
                "comparison": "has_any_of",
                "value": [existing["id"]],
            }
        ],
    )
    if len(lines) != len(resolution.lines):
        issues.append(
            f"Existing order has {len(lines)} line(s); PDF has {len(resolution.lines)}."
        )
    return issues


def _review(config: AppConfig, source: Path, result: JobResult) -> JobResult:
    report: dict[str, Any] = {
        "outcome": result.outcome.value,
        "message": result.message,
        "issues": result.issues,
        "confirmation_mismatches": result.confirmation_mismatches,
        "source_path": result.source_path,
    }
    if result.extracted:
        report["extracted"] = asdict(result.extracted)
        report["extracted"].pop("raw_text", None)
    if result.resolution and result.resolution.customer:
        report["customer"] = result.resolution.customer.title
    if result.written:
        report["written"] = {"order_id": result.written.order_id, "line_ids": result.written.line_ids}
    filed = filing.quarantine(source, config.review_dir, report)
    result.filed_path = str(filed)
    result.message = f"{result.message} Quarantined at {filed}."
    return result
