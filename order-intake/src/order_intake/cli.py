from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from order_intake.config import load_config, require_credentials
from order_intake.inspect_workspace import inspect_workspace
from order_intake.models import JobResult
from order_intake.pdf_extract import extract_pdf
from order_intake.pipeline import process_inbox, process_pdf
from order_intake.smartsuite.client import SmartSuiteClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="order-intake",
        description="Read VA purchase-order PDFs and create confirmed SmartSuite orders.",
    )
    parser.add_argument(
        "--config",
        default=os.environ.get("ORDER_INTAKE_CONFIG", "config.yaml"),
        help="Path to config.yaml (default: ./config.yaml or ORDER_INTAKE_CONFIG).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("inspect", help="Dump SmartSuite tables/fields and a suggested mapping.")

    extract = sub.add_parser("extract", help="Parse one PDF and print structured fields. Does not write.")
    extract.add_argument("pdf")

    process = sub.add_parser("process", help="Process every PDF in the inbox folder.")
    process.add_argument("--commit", action="store_true", help="Create records in SmartSuite after unique matches.")

    one = sub.add_parser("process-one", help="Process a single PDF.")
    one.add_argument("pdf")
    one.add_argument("--commit", action="store_true")

    watch = sub.add_parser("watch", help="Poll the inbox folder and process new PDFs.")
    watch.add_argument("--commit", action="store_true")
    watch.add_argument("--interval", type=int, default=30, help="Seconds between scans.")

    args = parser.parse_args(argv)
    if args.command == "extract":
        return _cmd_extract(args.pdf)
    config = load_config(args.config)
    require_credentials(config)
    client = SmartSuiteClient(config)
    if args.command == "inspect":
        print(json.dumps(inspect_workspace(client), indent=2))
        return 0
    if args.command == "process":
        results = process_inbox(config, client, commit=args.commit)
        return _print_results(results)
    if args.command == "process-one":
        result = process_pdf(config, client, args.pdf, commit=args.commit)
        return _print_results([result])
    if args.command == "watch":
        return _cmd_watch(config, client, commit=args.commit, interval=args.interval)
    return 2


def _cmd_extract(pdf: str) -> int:
    order = extract_pdf(pdf)
    payload = {
        "po_number": order.po_number,
        "contract_number": order.contract_number,
        "requisition": order.requisition,
        "order_date": order.order_date,
        "station": order.station,
        "customer_name": order.customer_name,
        "ship_to": {
            "line1": order.ship_to.line1,
            "line2": order.ship_to.line2,
            "city": order.ship_to.city,
            "state": order.ship_to.state,
            "postal_code": order.ship_to.postal_code,
        },
        "contact_name": order.contact_name,
        "contact_email": order.contact_email,
        "contact_phone": order.contact_phone,
        "total": str(order.total) if order.total is not None else None,
        "issues": order.critical_issues(),
        "lines": [
            {
                "clin": line.clin,
                "description": line.description,
                "sku": line.sku,
                "nsn": line.nsn,
                "quantity": str(line.quantity) if line.quantity is not None else None,
                "unit": line.unit,
                "unit_price": str(line.unit_price) if line.unit_price is not None else None,
                "amount": str(line.amount) if line.amount is not None else None,
                "issues": line.issues,
            }
            for line in order.lines
        ],
    }
    print(json.dumps(payload, indent=2))
    return 1 if order.critical_issues() else 0


def _cmd_watch(config, client, *, commit: bool, interval: int) -> int:
    inbox = config.inbox_dir
    inbox.mkdir(parents=True, exist_ok=True)
    print(f"Watching {inbox} every {interval}s (commit={commit}). Ctrl-C to stop.", file=sys.stderr)
    try:
        while True:
            results = process_inbox(config, client, commit=commit)
            if results:
                _print_results(results)
            time.sleep(interval)
    except KeyboardInterrupt:
        return 0


def _print_results(results: list[JobResult]) -> int:
    if not results:
        print("No PDF purchase orders in the inbox.")
        return 0
    failed = False
    for result in results:
        status = "OK" if result.succeeded() or result.outcome.value == "resolved" else "REVIEW"
        if result.outcome.value in {"failed", "needs_review"}:
            failed = True
        print(f"[{status}] {Path(result.source_path).name}: {result.message}")
        for issue in result.issues:
            print(f"  - {issue}")
    return 1 if failed else 0
