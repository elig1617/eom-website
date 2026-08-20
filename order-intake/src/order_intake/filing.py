from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def safe_stem(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")
    return cleaned or fallback


def move_to_processed(source: Path, processed_dir: Path, po_number: str) -> Path:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    destination_dir = processed_dir / day
    destination_dir.mkdir(parents=True, exist_ok=True)
    name = f"PO-{safe_stem(po_number, source.stem)}{source.suffix.lower()}"
    destination = _unique_path(destination_dir / name)
    return Path(shutil.move(str(source), destination))


def quarantine(source: Path, review_dir: Path, report: dict[str, Any]) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = review_dir / f"{stamp}-{safe_stem(source.stem, 'po')}"
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / source.name
    if source.resolve() != destination.resolve():
        shutil.move(str(source), destination)
    (folder / "review.json").write_text(
        json.dumps(report, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    return destination


def write_sidecar(path: Path, payload: dict[str, Any]) -> Path:
    sidecar = path.with_suffix(path.suffix + ".json")
    sidecar.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    return sidecar


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    index = 2
    while True:
        candidate = path.with_name(f"{path.stem}-{index}{path.suffix}")
        if not candidate.exists():
            return candidate
        index += 1
