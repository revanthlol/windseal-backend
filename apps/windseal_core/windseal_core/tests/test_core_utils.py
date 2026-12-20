"""Unit tests for ownership guards, pagination, idempotency hashing, and schema invariants."""

from __future__ import annotations

import json
from pathlib import Path

from windseal_core.utils.idempotency import compute_request_hash
from windseal_core.utils.ownership import is_write_allowed
from windseal_core.utils.pagination import paginated_envelope, parse_pagination

APP_ROOT = Path(__file__).resolve().parents[1]


def test_ownership_enforcement_matrix():
    ok, _ = is_write_allowed("Sales Invoice", "Tally", is_from_adapter=False)
    assert not ok
    ok, _ = is_write_allowed("Sales Invoice", "Tally", is_from_adapter=True)
    assert ok
    ok, _ = is_write_allowed("Sales Invoice", "ERPNext", is_from_adapter=False)
    assert ok
    ok, _ = is_write_allowed("Sales Invoice", "ERPNext", is_from_adapter=True)
    assert not ok
    ok, _ = is_write_allowed("Lead", "Tally", is_from_adapter=False)
    assert ok


def test_pagination_clamping_and_envelope():
    assert parse_pagination(0, 500) == (1, 100, 0)
    assert parse_pagination(3, 20) == (3, 20, 40)
    env = paginated_envelope([{"name": "a"}], total=45, page=2, page_size=20)
    assert env["meta"] == {
        "page": 2,
        "page_size": 20,
        "total": 45,
        "total_pages": 3,
        "has_next": True,
    }


def test_idempotency_hash_is_order_independent():
    assert compute_request_hash({"a": 1, "b": 2}) == compute_request_hash({"b": 2, "a": 1})
    assert compute_request_hash({"a": 1}) != compute_request_hash({"a": 2})


def test_custom_field_and_doctype_integrity():
    custom_fields = json.loads((APP_ROOT / "fixtures" / "custom_field.json").read_text())
    assert len(custom_fields) == 105
    assert all(cf["module"] == "Windseal Core" for cf in custom_fields)

    roles = json.loads((APP_ROOT / "fixtures" / "role.json").read_text())
    role_names = {r["role_name"] for r in roles}
    assert "Windseal Tally Agent" in role_names
    assert "Windseal Admin" in role_names

    # Frappe v16 forbids frappe.db.commit() inside document hooks/controllers.
    for py_file in APP_ROOT.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        content = py_file.read_text()
        assert "frappe.db.commit(" not in content, f"Forbidden commit in {py_file}"

    # Tally XML details must remain isolated inside adapters/tally/.
    for py_file in APP_ROOT.rglob("*.py"):
        if "adapters" in py_file.parts or "tests" in py_file.parts:
            continue
        content = py_file.read_text()
        assert "xml.etree" not in content, f"XML parsing leaked into {py_file}"
