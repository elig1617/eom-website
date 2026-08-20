from __future__ import annotations

import json
from io import BytesIO
from urllib.error import HTTPError

import pytest

from order_intake.smartsuite.client import SmartSuiteClient, SmartSuiteError


class FakeResponse:
    def __init__(self, payload, status=200) -> None:
        self._payload = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None


class FakeOpener:
    def __init__(self, handler) -> None:
        self.handler = handler
        self.calls = []

    def urlopen(self, request, timeout=45):
        self.calls.append(request)
        return self.handler(request)


def test_create_record_sends_token_and_account_headers(app_config) -> None:
    def handler(request):
        assert request.get_header("Authorization") == "Token test-key"
        assert request.get_header("Account-id") or request.get_header("ACCOUNT-ID")
        assert request.get_full_url().endswith("/applications/tbl_orders/records/")
        body = json.loads(request.data.decode("utf-8"))
        assert body["po_number"] == "36C25026P0123"
        return FakeResponse({"id": "ord1", "po_number": "36C25026P0123"})

    opener = FakeOpener(handler)
    client = SmartSuiteClient(app_config, opener=opener)
    record = client.create_record(app_config.table("orders"), {"po_number": "36C25026P0123"})
    assert record["id"] == "ord1"


def test_http_error_includes_body(app_config) -> None:
    def handler(request):
        raise HTTPError(
            url=request.get_full_url(),
            code=422,
            msg="Invalid Request",
            hdrs=None,
            fp=BytesIO(b'{"error":"required field missing"}'),
        )

    client = SmartSuiteClient(app_config, opener=FakeOpener(handler))
    with pytest.raises(SmartSuiteError) as exc:
        client.create_record(app_config.table("orders"), {"po_number": "X"})
    assert exc.value.status == 422
    assert "required field missing" in str(exc.value)
