"""End-to-end unit tests for windseal_core.api.v1.* using a lightweight Frappe double."""

from __future__ import annotations

import importlib
import sys
import types
from typing import Any

import pytest

from windseal_core.tests.test_tally_adapter import SAMPLE_XML


class _AttrDict(dict):
    def __getattr__(self, key: str) -> Any:
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc

    def __setattr__(self, key: str, value: Any) -> None:
        self[key] = value


class _FakeFlags:
    def __init__(self) -> None:
        self.from_tally_adapter = False
        self.ignore_windseal_ownership = False


class _FakeDoc(_AttrDict):
    def __init__(self, data: dict[str, Any], store: "_FakeDB") -> None:
        super().__init__(data)
        self._store = store
        self.flags = _FakeFlags()

    def update(self, data: dict[str, Any]) -> None:  # type: ignore[override]
        super().update(data)

    def append(self, field: str, row: dict[str, Any]) -> None:
        self.setdefault(field, []).append(_AttrDict(row))

    def insert(self, ignore_permissions: bool = False) -> "_FakeDoc":
        if "name" not in self or not self["name"]:
            if self["doctype"] == "Windseal Idempotency Record":
                self["name"] = self["idempotency_key"]
            elif self["doctype"] == "Windseal Sync Batch":
                self["name"] = self["batch_id"]
            else:
                self["name"] = f"{self['doctype']}-{len(self._store.tables.get(self['doctype'], {})) + 1}"
        if self["doctype"] == "Lead":
            self.setdefault("status", "Lead")
        if self["doctype"] in ("Quotation", "Sales Order"):
            self.setdefault("status", "Draft")
            self.setdefault("grand_total", sum(i["qty"] * i["rate"] for i in self.get("items", [])))
        self._store.tables.setdefault(self["doctype"], {})[self["name"]] = self
        return self

    def save(self, ignore_permissions: bool = False) -> "_FakeDoc":
        self._store.tables.setdefault(self["doctype"], {})[self["name"]] = self
        return self

    def as_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.items() if k != "_store"}


class _FakeDB:
    def __init__(self) -> None:
        self.tables: dict[str, dict[str, _FakeDoc]] = {}

    def _match(self, doc: _FakeDoc, filters: dict[str, Any] | None, or_filters: list[Any] | None = None) -> bool:
        for k, v in (filters or {}).items():
            actual = doc.get(k, 0 if k == "tally_soft_deleted" else None)
            if isinstance(v, list) and len(v) == 2:
                op, target = v
                if op == "in" and actual not in target:
                    return False
                if op == "is" and target == "set" and not actual:
                    return False
                if op == "<" and not (actual < target):
                    return False
            elif actual != v:
                return False
        if or_filters:
            matched = False
            for field, op, val in or_filters:
                if op == "like":
                    needle = val.strip("%").lower()
                    if needle in str(doc.get(field, "")).lower():
                        matched = True
                        break
            if not matched:
                return False
        return True

    def exists(self, doctype: str, filters: Any = None) -> str | None:
        if doctype == "DocType":
            return filters
        if isinstance(filters, str):
            return filters if filters in self.tables.get(doctype, {}) else None
        for name, doc in self.tables.get(doctype, {}).items():
            if self._match(doc, filters):
                return name
        return None

    def get_value(self, doctype: str, filters: Any, fieldname: Any, as_dict: bool = False) -> Any:
        name = self.exists(doctype, filters)
        if not name:
            return None
        doc = self.tables[doctype][name]
        if isinstance(fieldname, list):
            return _AttrDict({f: doc.get(f) for f in fieldname}) if as_dict else tuple(doc.get(f) for f in fieldname)
        return doc.get(fieldname)

    def count(self, doctype: str, filters: dict[str, Any] | None = None) -> int:
        return sum(1 for d in self.tables.get(doctype, {}).values() if self._match(d, filters))

    def sql(self, query: str, params: Any = None, as_dict: bool = False) -> list[Any]:
        if as_dict:
            return []
        return [(1,)]

    def set_value(self, doctype: str, name: str, values: dict[str, Any], update_modified: bool = True) -> None:
        self.tables[doctype][name].update(values)

    def delete(self, doctype: str, filters: dict[str, Any]) -> None:
        pass


class _FrappeError(Exception):
    pass


@pytest.fixture()
def fake_frappe(monkeypatch: pytest.MonkeyPatch):
    db = _FakeDB()
    mod = types.ModuleType("frappe")
    mod.AuthenticationError = type("AuthenticationError", (_FrappeError,), {})
    mod.PermissionError = type("PermissionError", (_FrappeError,), {})
    mod.ValidationError = type("ValidationError", (_FrappeError,), {})
    mod.DoesNotExistError = type("DoesNotExistError", (_FrappeError,), {})
    mod.db = db
    mod.session = _AttrDict(user="admin@windseal.local")
    mod.local = _AttrDict(request=_AttrDict(headers={}))
    mod._roles = ["Windseal Admin", "Windseal Tally Agent", "Windseal Sales", "Windseal Accounts"]
    mod.get_roles = lambda user: mod._roles

    def _whitelist(*args: Any, **kwargs: Any):
        def _dec(fn):
            return fn
        return _dec

    def _throw(msg: str, exc: type[Exception] = _FrappeError):
        raise exc(msg)

    settings = _FakeDoc(
        {
            "doctype": "Windseal Sync Settings",
            "name": "Windseal Sync Settings",
            "sync_enabled": 1,
            "sync_phase": "Mirror",
            "write_back_enabled": 0,
            "poll_interval_seconds": 15,
            "reconcile_tolerance": 1.0,
            "tally_company_name": "",
            "tally_agent_status": "Unknown",
            "last_heartbeat_at": None,
            "last_alter_id": 0,
            "last_reconcile_at": None,
            "last_reconcile_status": "Never",
            "ownership_rules": [
                _AttrDict(entity_type="Customer", owner_system="Tally", cutover_at=None, notes=""),
                _AttrDict(entity_type="Item", owner_system="Tally", cutover_at=None, notes=""),
                _AttrDict(entity_type="Sales Invoice", owner_system="Tally", cutover_at=None, notes=""),
                _AttrDict(entity_type="Sales Order", owner_system="ERPNext", cutover_at=None, notes=""),
            ],
        },
        db,
    )
    settings.get_owner_for = lambda et: next(
        (r["owner_system"] for r in settings["ownership_rules"] if r["entity_type"] == et), "ERPNext"
    )
    settings.save()

    mod.whitelist = _whitelist
    mod.throw = _throw
    mod.get_single = lambda name: settings
    mod.get_doc = lambda *args: (
        db.tables[args[0]][args[1]] if len(args) == 2 else _FakeDoc(dict(args[0]), db)
    )
    mod.get_all = lambda dt, filters=None, or_filters=None, fields=None, pluck=None, start=0, page_length=25, limit_page_length=None, order_by=None: (
        [d.get(pluck) for d in db.tables.get(dt, {}).values() if db._match(d, filters, or_filters)]
        if pluck
        else [
            _AttrDict({f: d.get(f) for f in (fields or d.keys())})
            for d in list(db.tables.get(dt, {}).values())[start : start + (limit_page_length or page_length or 1000)]
            if db._match(d, filters, or_filters)
        ]
    )
    mod.generate_hash = lambda length=10: "TESTHASH01"[:length]
    mod.defaults = _AttrDict(get_global_default=lambda k: "Windseal Test Pvt Ltd")
    enqueued: list[dict[str, Any]] = []
    mod._enqueued = enqueued
    mod.enqueue = lambda method, **kw: enqueued.append({"method": method, **kw})

    utils_mod = types.ModuleType("frappe.utils")
    utils_mod.now_datetime = lambda: "2026-12-20 10:00:00"

    monkeypatch.setitem(sys.modules, "frappe", mod)
    monkeypatch.setitem(sys.modules, "frappe.utils", utils_mod)
    return mod


def test_masters_search_total_matches_filtered_results(fake_frappe):
    masters = importlib.reload(importlib.import_module("windseal_core.api.v1.masters"))
    for idx, (cname, gstin) in enumerate(
        [("Acme Seals", "27AAA"), ("Beta HVAC", "29BBB"), ("Gamma Doors", "27CCC")], start=1
    ):
        _FakeDoc(
            {
                "doctype": "Customer",
                "name": f"CUST-{idx}",
                "customer_name": cname,
                "gstin": gstin,
                "tally_soft_deleted": 0,
            },
            fake_frappe.db,
        ).insert()

    res = masters.list_customers(page=1, page_size=25, search="Acme")
    assert res["meta"]["total"] == 1
    assert len(res["data"]) == 1
    assert res["data"][0]["customer_name"] == "Acme Seals"

    with pytest.raises(fake_frappe.DoesNotExistError):
        masters.get_customer("DOES-NOT-EXIST")


def test_crm_idempotency_replay_and_conflict(fake_frappe):
    crm = importlib.reload(importlib.import_module("windseal_core.api.v1.crm"))
    first = crm.create_lead(lead_name="Rohan", company_name="Skyline", idempotency_key="lead-k1")
    replay = crm.create_lead(lead_name="Rohan", company_name="Skyline", idempotency_key="lead-k1")
    assert replay["_idempotent_replay"] is True
    assert replay["name"] == first["name"]

    with pytest.raises(fake_frappe.ValidationError):
        crm.create_lead(lead_name="Different", idempotency_key="lead-k1")

    updated = crm.update_lead_status(name=first["name"], status="Opportunity", idempotency_key="lead-k2")
    assert updated["status"] == "Opportunity"


def test_ingest_xml_heartbeat_and_reconcile_report(fake_frappe):
    ingest = importlib.reload(importlib.import_module("windseal_core.api.v1.ingest"))
    sync = importlib.reload(importlib.import_module("windseal_core.api.v1.sync"))

    hb = ingest.heartbeat(status="Online", last_alter_id=10, company="Windseal Test Pvt Ltd")
    assert hb["ok"] is True
    assert hb["last_alter_id"] == 10

    batch = ingest.ingest_xml(xml_payload=SAMPLE_XML, idempotency_key="xml-batch-1")
    assert batch["status"] == "Completed"
    assert batch["created"] == 3  # 1 customer + 1 item + 1 sales invoice
    assert batch["failed"] == 0

    rec = ingest.submit_reconcile_snapshot(
        report_date="2026-12-20",
        tally_rows=[{"category": "Trial Balance", "reference_key": "Sales", "amount": 1000.0}],
        erp_rows=[{"category": "Trial Balance", "reference_key": "Sales", "amount": 1000.0}],
        idempotency_key="rec-1",
    )
    assert rec["overall_status"] == "Matched"
    detail = sync.get_reconcile_report(rec["report_name"])
    assert len(detail["lines"]) == 1

    dash = sync.dashboard()
    assert dash["tally_agent_status"] == "Online"
    assert dash["last_alter_id"] == 105


def test_rbac_blocks_unauthorized_user(fake_frappe):
    ingest = importlib.reload(importlib.import_module("windseal_core.api.v1.ingest"))
    fake_frappe._roles = ["Windseal Sales"]
    with pytest.raises(fake_frappe.PermissionError):
        ingest.heartbeat(status="Online")


def test_transactions_create_sales_order_and_detail(fake_frappe):
    tx = importlib.reload(importlib.import_module("windseal_core.api.v1.transactions"))
    created = tx.create_sales_order(
        customer="Acme Seals",
        delivery_date="2026-12-30",
        items=[{"item_code": "GASKET-1", "qty": 5, "rate": 100}],
        idempotency_key="so-1",
    )
    detail = tx.get_sales_order(created["name"])
    assert detail["customer"] == "Acme Seals"
    assert len(detail["items"]) == 1


def test_backfill_queue_master_writes_and_retry_log(fake_frappe):
    masters = importlib.reload(importlib.import_module("windseal_core.api.v1.masters"))
    tx = importlib.reload(importlib.import_module("windseal_core.api.v1.transactions"))
    ingest = importlib.reload(importlib.import_module("windseal_core.api.v1.ingest"))
    sync = importlib.reload(importlib.import_module("windseal_core.api.v1.sync"))

    sup = masters.upsert_supplier(supplier_name="Apex Rubber", idempotency_key="sup-1")
    assert sup["action"] == "created"
    itm = masters.upsert_item(item_code="GSK-10", standard_rate=42.5, idempotency_key="itm-1")
    assert itm["action"] == "created"

    with pytest.raises(fake_frappe.ValidationError):
        tx.create_payment_entry(
            payment_type="Receive",
            party_type="Customer",
            party="Acme",
            paid_amount=0,
            idempotency_key="pay-bad",
        )

    queued = ingest.enqueue_backfill(xml_payload=SAMPLE_XML, batch_prefix="BF1", idempotency_key="bf-1")
    assert queued["queued"] is True
    assert any(j["method"].endswith("process_xml_backfill_chunk") for j in fake_frappe._enqueued)

    # ERP rows auto-computed from MariaDB when omitted.
    rec = ingest.submit_reconcile_snapshot(
        report_date="2026-12-20",
        tally_rows=[{"category": "Trial Balance", "reference_key": "Sales", "amount": 500.0}],
        idempotency_key="rec-auto-1",
    )
    assert rec["overall_status"] == "Drift Detected"

    # Retry a failed sync log after saving raw payload.
    failed = _FakeDoc(
        {
            "doctype": "Windseal Sync Log",
            "batch": "DEMO-BATCH-001",
            "entity_type": "Customer",
            "status": "Failed",
            "raw_payload_json": '{"doctype":"Customer","customer_name":"Retried Co","tally_guid":"g-ret-1","tally_alter_id":9}',
        },
        fake_frappe.db,
    ).insert()
    retried = sync.retry_sync_log(log_name=failed["name"], idempotency_key="retry-k1")
    assert retried["action"] == "created"

    # reconcile_deletes must reject arbitrary non-controlled DocTypes.
    with pytest.raises(fake_frappe.PermissionError):
        ingest.reconcile_deletes(doctype="User", active_tally_guids=[], idempotency_key="del-bad")

