from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class FieldMap:
    slug: str
    type: str
    new_value: str | None = None


@dataclass(frozen=True)
class TableMap:
    id: str
    fields: dict[str, FieldMap]

    def field(self, name: str) -> FieldMap:
        try:
            return self.fields[name]
        except KeyError as exc:
            raise KeyError(f"Config is missing field mapping {name!r}") from exc

    def has_field(self, name: str) -> bool:
        return name in self.fields


@dataclass(frozen=True)
class AppConfig:
    inbox_dir: Path
    processed_dir: Path
    review_dir: Path
    require_contact: bool
    base_url: str
    api_key: str
    account_id: str
    tables: dict[str, TableMap]
    source_path: Path

    def table(self, name: str) -> TableMap:
        try:
            return self.tables[name]
        except KeyError as exc:
            raise KeyError(f"Config is missing table mapping {name!r}") from exc


def _as_field(raw: Any) -> FieldMap:
    if not isinstance(raw, dict) or "slug" not in raw or "type" not in raw:
        raise ValueError(f"Field mapping must include slug and type: {raw!r}")
    return FieldMap(
        slug=str(raw["slug"]),
        type=str(raw["type"]),
        new_value=str(raw["new_value"]) if raw.get("new_value") is not None else None,
    )


def _as_table(raw: Any) -> TableMap:
    if not isinstance(raw, dict) or "id" not in raw or "fields" not in raw:
        raise ValueError(f"Table mapping must include id and fields: {raw!r}")
    fields = {name: _as_field(value) for name, value in raw["fields"].items()}
    return TableMap(id=str(raw["id"]), fields=fields)


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path).expanduser().resolve()
    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError("Config root must be a mapping.")

    smartsuite = data.get("smartsuite") or {}
    tables = {name: _as_table(raw) for name, raw in (data.get("tables") or {}).items()}
    api_key = os.environ.get("SMARTSUITE_API_KEY", "").strip()
    account_id = os.environ.get("SMARTSUITE_ACCOUNT_ID", "").strip()

    root = config_path.parent
    return AppConfig(
        inbox_dir=_resolve_dir(root, data.get("inbox_dir", "./inbox")),
        processed_dir=_resolve_dir(root, data.get("processed_dir", "./processed")),
        review_dir=_resolve_dir(root, data.get("review_dir", "./review")),
        require_contact=bool(data.get("require_contact", True)),
        base_url=str(smartsuite.get("base_url", "https://app.smartsuite.com/api/v1")).rstrip("/"),
        api_key=api_key,
        account_id=account_id,
        tables=tables,
        source_path=config_path,
    )


def _resolve_dir(root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def require_credentials(config: AppConfig) -> None:
    missing = []
    if not config.api_key:
        missing.append("SMARTSUITE_API_KEY")
    if not config.account_id:
        missing.append("SMARTSUITE_ACCOUNT_ID")
    if missing:
        raise SystemExit(
            "Missing SmartSuite credentials: "
            + ", ".join(missing)
            + ". Set them in the environment (see .env.example)."
        )
