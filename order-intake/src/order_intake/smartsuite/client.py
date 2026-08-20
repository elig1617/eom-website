from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from order_intake.config import AppConfig, FieldMap, TableMap
from order_intake.smartsuite.fields import encode_value


class SmartSuiteError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.body = body


class SmartSuiteClient:
    """Thin REST wrapper for the documented SmartSuite record and table APIs."""

    def __init__(self, config: AppConfig, opener: Any | None = None) -> None:
        self.config = config
        self._opener = opener

    def list_tables(self, solution: str | None = None) -> list[dict[str, Any]]:
        query = {"solution": solution} if solution else None
        payload = self._request("GET", "/applications/", query=query)
        if isinstance(payload, list):
            return payload
        raise SmartSuiteError("Unexpected list-tables response.")

    def get_table(self, table_id: str) -> dict[str, Any]:
        payload = self._request("GET", f"/applications/{table_id}/")
        if isinstance(payload, dict):
            return payload
        raise SmartSuiteError("Unexpected get-table response.")

    def list_records(
        self,
        table: TableMap,
        filters: list[dict[str, Any]] | None = None,
        operator: str = "and",
        hydrated: bool = True,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        offset = 0
        while True:
            body: dict[str, Any] = {"hydrated": hydrated, "sort": []}
            if filters:
                body["filter"] = {"operator": operator, "fields": filters}
            query = {"offset": str(offset), "limit": str(limit)}
            payload = self._request(
                "POST",
                f"/applications/{table.id}/records/list/",
                query=query,
                body=body,
            )
            page = payload.get("items") if isinstance(payload, dict) else None
            if page is None:
                raise SmartSuiteError("Unexpected list-records response.")
            items.extend(page)
            total = payload.get("total")
            if not page or len(page) < limit:
                break
            offset += limit
            if total is not None and len(items) >= int(total):
                break
        return items

    def get_record(self, table: TableMap, record_id: str, hydrated: bool = True) -> dict[str, Any]:
        query = {"hydrated": "true"} if hydrated else None
        payload = self._request(
            "GET",
            f"/applications/{table.id}/records/{record_id}/",
            query=query,
        )
        if isinstance(payload, dict):
            return payload
        raise SmartSuiteError("Unexpected get-record response.")

    def create_record(self, table: TableMap, fields: dict[str, Any]) -> dict[str, Any]:
        payload = self._request(
            "POST",
            f"/applications/{table.id}/records/",
            body=self._encode_fields(table, fields),
        )
        if isinstance(payload, dict):
            return payload
        raise SmartSuiteError("Unexpected create-record response.")

    def bulk_create_records(self, table: TableMap, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        created: list[dict[str, Any]] = []
        for chunk in _chunks(records, 25):
            payload = self._request(
                "POST",
                f"/applications/{table.id}/records/bulk/",
                body={"items": [self._encode_fields(table, item) for item in chunk]},
            )
            if isinstance(payload, list):
                created.extend(payload)
            elif isinstance(payload, dict) and isinstance(payload.get("items"), list):
                created.extend(payload["items"])
            else:
                raise SmartSuiteError("Unexpected bulk-create response.")
        return created

    def find_by_text(self, table: TableMap, field: FieldMap, value: str) -> list[dict[str, Any]]:
        return self.list_records(
            table,
            filters=[{"field": field.slug, "comparison": "is", "value": value}],
        )

    def find_contains(self, table: TableMap, field: FieldMap, value: str) -> list[dict[str, Any]]:
        return self.list_records(
            table,
            filters=[{"field": field.slug, "comparison": "contains", "value": value}],
        )

    def _encode_fields(self, table: TableMap, fields: dict[str, Any]) -> dict[str, Any]:
        encoded: dict[str, Any] = {}
        slug_to_type = {field.slug: field.type for field in table.fields.values()}
        for slug, value in fields.items():
            field_type = slug_to_type.get(slug, "textfield")
            encoded[slug] = encode_value(field_type, value)
        return encoded

    def _request(
        self,
        method: str,
        path: str,
        query: dict[str, str] | None = None,
        body: dict[str, Any] | None = None,
    ) -> Any:
        url = f"{self.config.base_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Authorization", f"Token {self.config.api_key}")
        request.add_header("ACCOUNT-ID", self.config.account_id)
        request.add_header("Content-Type", "application/json")
        opener = self._opener or urllib.request
        try:
            with opener.urlopen(request, timeout=45) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise SmartSuiteError(
                f"SmartSuite {method} {path} failed ({exc.code}): {detail[:800]}",
                status=exc.code,
                body=detail,
            ) from exc
        except urllib.error.URLError as exc:
            raise SmartSuiteError(f"SmartSuite {method} {path} failed: {exc}") from exc
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))


def _chunks(items: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    return [items[index : index + size] for index in range(0, len(items), size)]
