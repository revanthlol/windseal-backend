"""Unit tests for Windseal Hardware Industries domain bootstrap, catalog, stock, warranty, and enquiry APIs."""

from __future__ import annotations

import importlib

import pytest

from windseal_core.domain import (
    BRANCHES,
    BRANDS,
    CUSTOMER_GROUPS,
    DEFAULT_WARRANTY_DAYS,
    ITEM_GROUPS,
    compute_warranty_status,
)
from windseal_core.tests.test_api_v1 import _FakeDoc, fake_frappe  # noqa: F401


def test_warranty_policy_calculation():
    active = compute_warranty_status("2020-01-01", DEFAULT_WARRANTY_DAYS, "2026-12-20")
    assert active["in_warranty"] is True
    assert active["warranty_years"] == 10.0
    assert active["days_remaining"] > 1000

    expired = compute_warranty_status("2010-01-01", DEFAULT_WARRANTY_DAYS, "2026-12-20")
    assert expired["in_warranty"] is False
    assert expired["days_remaining"] == 0

    disabled = compute_warranty_status("2026-01-01", 0, "2026-12-20")
    assert disabled["in_warranty"] is False


def test_domain_constants_match_windseal_hardware():
    cities = {b["city"] for b in BRANCHES}
    assert {"Hyderabad", "Bengaluru", "Hooghly"} == cities
    assert {"Windseal", "SIEGENIA", "Wacker"} == set(BRANDS)
    assert "ESPAG & Multipoint Locks" in ITEM_GROUPS
    assert "Rollers & Wheels" in ITEM_GROUPS
    assert "Fabricator" in CUSTOMER_GROUPS


def test_catalog_branches_warranty_overview_and_enquiry(fake_frappe):
    catalog = importlib.reload(importlib.import_module("windseal_core.api.v1.catalog"))

    _FakeDoc(
        {
            "doctype": "Item",
            "name": "WS-RLR-ADJ-120",
            "item_code": "WS-RLR-ADJ-120",
            "item_name": "Heavy-Duty Adjustable Door Roller",
            "item_group": "Rollers & Wheels",
            "brand": "Windseal",
            "disabled": 0,
            "tally_soft_deleted": 0,
            "ws_system_type": "Sliding",
            "ws_material": "SS 304",
            "ws_finish": "Silver",
            "ws_load_capacity_kg": 120.0,
            "warranty_period": DEFAULT_WARRANTY_DAYS,
        },
        fake_frappe.db,
    ).insert()

    res = catalog.list_catalog(brand="Windseal", system_type="Sliding", search="Roller")
    assert res["meta"]["total"] == 1
    assert res["data"][0]["item_code"] == "WS-RLR-ADJ-120"

    branches = catalog.list_branches()
    assert len(branches["branches"]) == 5

    cats = catalog.list_categories()
    assert len(cats["categories"]) == len(ITEM_GROUPS)

    _FakeDoc(
        {
            "doctype": "Sales Invoice",
            "name": "SINV-001",
            "customer": "Deccan uPVC Fabricators",
            "posting_date": "2024-06-01",
            "ws_warranty_applicable": 1,
        },
        fake_frappe.db,
    ).insert()

    w = catalog.check_warranty(sales_invoice="SINV-001", item_code="WS-RLR-ADJ-120")
    assert w["in_warranty"] is True
    assert w["warranty_years"] == 10.0

    overview = catalog.business_overview()
    assert overview["active_skus"] == 1

    # Public website enquiry validates required fields and creates a CRM Lead.
    with pytest.raises(fake_frappe.ValidationError):
        catalog.submit_enquiry(contact_name="", phone="")

    enq = catalog.submit_enquiry(
        contact_name="Suresh Reddy",
        phone="+919876543210",
        company_name="Apex Windows",
        city_state="Hyderabad, Telangana",
        product_interest="Sliding ESPAG, Rollers",
        estimated_openings=150,
    )
    assert enq["status"] == "received"
    assert fake_frappe.db.exists("Lead", enq["reference_id"])
