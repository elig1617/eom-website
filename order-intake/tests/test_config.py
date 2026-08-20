from __future__ import annotations

from order_intake.config import load_config


def test_load_example_config(tmp_path, monkeypatch) -> None:
    source = (tmp_path / "config.yaml")
    example = (
        __import__("pathlib").Path(__file__).resolve().parents[1] / "config.example.yaml"
    )
    source.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("SMARTSUITE_API_KEY", "secret")
    monkeypatch.setenv("SMARTSUITE_ACCOUNT_ID", "abcd1234")
    config = load_config(source)
    assert config.account_id == "abcd1234"
    assert config.table("orders").field("po_number").slug.startswith("REPLACE_")
    assert config.require_contact is True
