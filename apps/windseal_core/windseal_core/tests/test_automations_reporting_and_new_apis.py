"""Unit tests for automation policy, reporting aggregations, new v1 APIs, and failed-row counting."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest

from windseal_core.adapters.tally.models import TallyLedger
from windseal_core.adapters.tally.service import ingest_mapped_records
from windseal_core.reporting import compute_ageing_buckets, compute_sales_trend
from windseal_core.tests.test_api_v1 import _AttrDict, _FakeDoc, fake_frappe  # noqa: F401
from windseal_core.utils.automations import (
    build_low_stock_alert_payload,
    build_overdue_invoice_payload,
    build_weekly_digest_payload,
    dispatch_automation,
)


def test_ageing_buckets_and_sales_trend_computation():
    invoices = [
        {"posting_date": "2026-12-20", "due_date": "2026-12-10", "grand_total": 1000, "outstanding_amount": 1000},
        {"posting_date": "2026-11-10", "due_date": "2026-11-15", "grand_total": 2000, "outstanding_amount": 1500},
        {"posting_date": "2026-10-01", "due_date": "2026-10-10", "grand_total": 3000, "outstanding_amount": 3000},
        {"posting_date": "2026-08-01", "due_date": "2026-08-15", "grand_total": 4000, "outstanding_amount": 4000},
        {"posting_date": "2026-12-20", "due_date": "2026-12-25", "grand_total": 500, "outstanding_amount": 0},
    ]
    buckets = {b["bucket"]: b for b in compute_ageing_buckets(invoices, as_of="2026-12-26")}
    assert buckets["0-30 Days"]["amount"] == 1000.0
    assert buckets["31-60 Days"]["amount"] == 1500.0
    assert buckets["61-90 Days"]["amount"] == 3000.0
    assert buckets[">90 Days"]["amount"] == 4000.0

    trend = compute_sales_trend(invoices, days=30, as_of="2026-12-26")
    assert trend == [{"date": "2026-12-20", "amount": 1500.0, "count": 2}]


def test_automation_payload_builders_and_policy_adapter():
    low = build_low_stock_alert_payload(
        [
            {"item_code": "WS-1", "item_name": "Roller", "warehouse": "WH-1", "actual_qty": 4},
            {"item_code": "WS-2", "item_name": "Handle", "warehouse": "WH-1", "actual_qty": 40},
        ],
        threshold=10,
    )
    assert low is not None
    assert low["audience"] == "internal_staff"
    assert low["details"]["count"] == 1

    overdue = build_overdue_invoice_payload(
        [
            {
                "name": "SINV-10",
                "customer": "Deccan uPVC",
                "ws_dispatch_branch": "WH-1",
                "due_date": "2026-12-01",
                "outstanding_amount": 12000,
                "mobile_no": "+919800000001",
                "email_id": "ap@deccan.example",
            },
            {
                "name": "SINV-11",
                "customer": "Paid Co",
                "due_date": "2026-12-01",
                "outstanding_amount": 0,
            },
        ],
        as_of="2026-12-26",
    )
    assert overdue is not None
    assert overdue["audience"] == "internal_staff"
    assert overdue["details"]["invoices"][0]["days_overdue"] == 25
    assert overdue["details"]["invoices"][0]["contact_phone"] == "+919800000001"

    digest = build_weekly_digest_payload({"revenue_total": 50000, "receivables_outstanding": 12000, "open_leads": 4, "low_stock_bins": 2})
    assert digest["event"] == "executive.weekly_digest"

    sent: list[tuple[str, dict]] = []
    settings_off = SimpleNamespace(
        n8n_base_url="http://n8n:5678",
        low_stock_alerts_enabled=0,
        email_alerts_enabled=1,
        alert_recipient_emails="ops@windseal.local",
        org_display_name="Windseal Hardware Industries",
    )
    assert (
        dispatch_automation(
            settings_off,
            path="/webhook/windseal-low-stock",
            payload=low,
            policy_flag="low_stock_alerts_enabled",
            transport=lambda u, p: sent.append((u, p)),
        )
        is False
    )

    settings_on = SimpleNamespace(**{**settings_off.__dict__, "low_stock_alerts_enabled": 1})
    assert (
        dispatch_automation(
            settings_on,
            path="/webhook/windseal-low-stock",
            payload=low,
            policy_flag="low_stock_alerts_enabled",
            transport=lambda u, p: sent.append((u, p)),
        )
        is True
    )
    assert sent[0][0] == "http://n8n:5678/webhook/windseal-low-stock"
    assert sent[0][1]["recipients"] == ["ops@windseal.local"]


def test_auth_staff_settings_and_branch_filter_apis(fake_frappe):
    fake_frappe.local.login_manager = SimpleNamespace(
        authenticate=lambda user, pwd: setattr(fake_frappe.session, "user", user),
        post_login=lambda: None,
        logout=lambda: setattr(fake_frappe.session, "user", "Guest"),
    )
    _FakeDoc(
        {"doctype": "User", "name": "admin@windseal.local", "full_name": "Admin User", "email": "admin@windseal.local"},
        fake_frappe.db,
    ).insert()
    _FakeDoc(
        {
            "doctype": "Warehouse",
            "name": "Bachupally Head Office - WHI",
            "warehouse_name": "Bachupally Head Office",
            "city": "Hyderabad",
            "ws_is_windseal_branch": 1,
            "ws_branch_manager": "Charan Kumar",
        },
        fake_frappe.db,
    ).insert()

    auth = importlib.reload(importlib.import_module("windseal_core.api.v1.auth"))
    logged = auth.login(usr="admin@windseal.local", pwd="windseal-demo")
    assert logged["user"] == "admin@windseal.local"
    assert logged["is_admin"] is True
    assert logged["ownership_rules"]["Customer"] == "Tally"
    assert auth.me()["user"] == "admin@windseal.local"

    staff = importlib.reload(importlib.import_module("windseal_core.api.v1.staff"))
    added = staff.upsert_staff(
        full_name="Kavya Sharma",
        email="kavya@windseal.local",
        branch="Bachupally Head Office - WHI",
        department="Accounts",
        role_title="Senior Accountant",
        idempotency_key="staff-1",
    )
    assert added["action"] == "created"
    listed = staff.list_staff(branch="Bachupally Head Office - WHI", department="Accounts")
    assert listed["meta"]["total"] == 1
    assert staff.get_staff(added["name"])["email"] == "kavya@windseal.local"

    settings_api = importlib.reload(importlib.import_module("windseal_core.api.v1.settings"))
    updated = settings_api.update_settings(
        weekly_digest_enabled=1,
        low_stock_threshold=15,
        alert_recipient_emails="accounts@windseal.local",
        branch_name="Bachupally Head Office - WHI",
        branch_manager="Charan K",
        ownership_updates={"Customer": "ERPNext"},
        idempotency_key="set-1",
    )
    assert updated["notifications"]["weekly_digest_enabled"] is True
    assert updated["notifications"]["low_stock_threshold"] == 15
    assert updated["ownership_rules"]["Customer"] == "ERPNext"

    # Branch filter works uniformly across masters & transactions via gateway DocQuerySpec.
    masters = importlib.reload(importlib.import_module("windseal_core.api.v1.masters"))
    _FakeDoc(
        {
            "doctype": "Customer",
            "name": "C-B1",
            "customer_name": "Hyd Co",
            "ws_preferred_branch": "Bachupally Head Office - WHI",
            "tally_soft_deleted": 0,
        },
        fake_frappe.db,
    ).insert()
    _FakeDoc(
        {
            "doctype": "Customer",
            "name": "C-B2",
            "customer_name": "Blr Co",
            "ws_preferred_branch": "Bengaluru Yelahanka Branch - WHI",
            "tally_soft_deleted": 0,
        },
        fake_frappe.db,
    ).insert()
    custs = masters.list_customers(branch="Bachupally Head Office - WHI")
    assert custs["meta"]["total"] == 1
    assert custs["data"][0]["customer_name"] == "Hyd Co"


def test_ingest_counts_failed_row_once(fake_frappe, monkeypatch: pytest.MonkeyPatch):
    def _boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("windseal_core.adapters.tally.service._upsert_by_guid", _boom)
    res = ingest_mapped_records(
        source="Tally Delta",
        entity_type="Ledger",
        tally_company="Windseal",
        ledgers=[
            TallyLedger(
                guid="g-err-1",
                name="Broken Ledger",
                parent_group="Sundry Debtors",
                alter_id=1,
            )
        ],
    )
    assert res["failed"] == 1
    assert res["status"] == "Failed"
