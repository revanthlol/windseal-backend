"""Windseal Hardware catalog, multi-branch stock, warranty, KPI overview, and public enquiry APIs."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.domain import (
    BRANCHES,
    BRANDS,
    CUSTOMER_GROUPS,
    DEFAULT_WARRANTY_DAYS,
    ITEM_GROUPS,
    REGIONS,
    compute_warranty_status,
)
from windseal_core.utils.auth import READ_ROLES, require_roles
from windseal_core.utils.gateway import query_page
from windseal_core.utils.idempotency import execute_idempotent
from windseal_core.utils.pagination import paginated_envelope, parse_pagination

CATALOG_FIELDS = (
    "name",
    "item_code",
    "item_name",
    "item_group",
    "brand",
    "stock_uom",
    "gst_hsn_code",
    "standard_rate",
    "warranty_period",
    "ws_system_type",
    "ws_material",
    "ws_finish",
    "ws_profile_series",
    "ws_size_mm",
    "ws_load_capacity_kg",
    "ws_pack_qty",
    "ws_is_manufactured",
    "modified",
)


@frappe.whitelist(methods=["GET"])
def list_catalog(
    page: int = 1,
    page_size: int = 25,
    item_group: str | None = None,
    brand: str | None = None,
    system_type: str | None = None,
    material: str | None = None,
    finish: str | None = None,
    min_load_kg: float | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    """Browse Windseal's uPVC & aluminium hardware catalog with technical spec filters."""
    filters: dict[str, Any] = {"disabled": 0, "tally_soft_deleted": 0}
    if item_group:
        filters["item_group"] = item_group
    if brand:
        filters["brand"] = brand
    if system_type:
        filters["ws_system_type"] = system_type
    if material:
        filters["ws_material"] = material
    if finish:
        filters["ws_finish"] = finish
    if min_load_kg is not None and str(min_load_kg) != "":
        filters["ws_load_capacity_kg"] = [">=", float(min_load_kg)]

    return query_page(
        "Item",
        roles=READ_ROLES,
        fields=CATALOG_FIELDS,
        page=page,
        page_size=page_size,
        filters=filters,
        search=search,
        search_fields=("item_code", "item_name", "gst_hsn_code", "ws_profile_series", "ws_size_mm"),
        order_by="item_group asc, item_name asc",
    )


@frappe.whitelist(methods=["GET"])
def list_categories() -> dict[str, Any]:
    """Return Windseal's hardware categories, brands, customer segments, and India regions."""
    require_roles(READ_ROLES)
    counts = frappe.db.sql(
        """
        SELECT item_group, COUNT(*) AS item_count
        FROM `tabItem`
        WHERE disabled = 0 AND tally_soft_deleted = 0
        GROUP BY item_group
        """,
        as_dict=True,
    )
    by_group = {r["item_group"]: int(r["item_count"] or 0) for r in (counts or [])}
    return {
        "categories": [{"name": g, "item_count": by_group.get(g, 0)} for g in ITEM_GROUPS],
        "brands": list(BRANDS),
        "customer_groups": list(CUSTOMER_GROUPS),
        "regions": list(REGIONS),
    }


@frappe.whitelist(methods=["GET"])
def list_branches() -> dict[str, Any]:
    """Return Windseal's head office, factory, and regional dispatch branches."""
    require_roles(READ_ROLES)
    return {"branches": list(BRANCHES)}


@frappe.whitelist(methods=["GET"])
def branch_stock(
    page: int = 1,
    page_size: int = 50,
    warehouse: str | None = None,
    item_code: str | None = None,
    low_stock_only: int = 0,
    threshold: float = 10.0,
) -> dict[str, Any]:
    """Read live per-branch stock quantities from ERPNext `tabBin`."""
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters: dict[str, Any] = {}
    if warehouse:
        filters["warehouse"] = warehouse
    if item_code:
        filters["item_code"] = item_code
    if int(bool(low_stock_only)):
        filters["actual_qty"] = ["<=", float(threshold or 10.0)]

    total = frappe.db.count("Bin", filters=filters)
    rows = frappe.get_all(
        "Bin",
        filters=filters,
        fields=["item_code", "warehouse", "actual_qty", "reserved_qty", "projected_qty", "valuation_rate"],
        order_by="actual_qty asc, item_code asc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


@frappe.whitelist(methods=["GET"])
def check_warranty(sales_invoice: str, item_code: str = "") -> dict[str, Any]:
    """Check Windseal's 10-year invoice-date warranty eligibility for an invoice/item."""
    from datetime import date

    require_roles(READ_ROLES)
    if not sales_invoice or not frappe.db.exists("Sales Invoice", sales_invoice):
        frappe.throw(f"Sales Invoice '{sales_invoice}' not found.", frappe.DoesNotExistError)

    inv = frappe.get_doc("Sales Invoice", sales_invoice)
    applicable = bool(inv.get("ws_warranty_applicable", 1))
    warranty_days = DEFAULT_WARRANTY_DAYS
    if item_code and frappe.db.exists("Item", item_code):
        item_days = frappe.db.get_value("Item", item_code, "warranty_period")
        if item_days:
            warranty_days = int(item_days)

    status = compute_warranty_status(
        str(inv.posting_date),
        warranty_days if applicable else 0,
        date.today().isoformat(),
    )
    return {
        "sales_invoice": inv.name,
        "customer": inv.customer,
        "item_code": item_code or None,
        "warranty_applicable": applicable,
        **status,
    }


@frappe.whitelist(methods=["GET"])
def business_overview() -> dict[str, Any]:
    """Single-call KPI summary for the frontend home dashboard (avoids 6 chatty requests)."""
    require_roles(READ_ROLES)

    def _scalar(query: str) -> float:
        res = frappe.db.sql(query, as_dict=True)
        return float((res[0].get("val") if res else 0.0) or 0.0)

    return {
        "revenue_total": _scalar(
            "SELECT SUM(grand_total) AS val FROM `tabSales Invoice` WHERE docstatus = 1 AND tally_soft_deleted = 0"
        ),
        "receivables_outstanding": _scalar(
            "SELECT SUM(outstanding_amount) AS val FROM `tabSales Invoice` WHERE docstatus = 1 AND tally_soft_deleted = 0"
        ),
        "payables_outstanding": _scalar(
            "SELECT SUM(outstanding_amount) AS val FROM `tabPurchase Invoice` WHERE docstatus = 1 AND tally_soft_deleted = 0"
        ),
        "open_sales_orders": int(frappe.db.count("Sales Order", {"status": ["not in", ["Completed", "Cancelled", "Closed"]]})),
        "open_leads": int(frappe.db.count("Lead", {"status": ["in", ["Lead", "Open", "Replied", "Opportunity"]]})),
        "active_skus": int(frappe.db.count("Item", {"disabled": 0, "tally_soft_deleted": 0})),
        "low_stock_bins": int(frappe.db.count("Bin", {"actual_qty": ["<=", 10]})),
    }


@frappe.whitelist(allow_guest=True, methods=["POST"])
def submit_enquiry(
    contact_name: str,
    phone: str,
    company_name: str = "",
    email: str = "",
    city_state: str = "",
    product_interest: str = "",
    estimated_openings: int = 0,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Public website / catalogue enquiry intake (creates a CRM Lead only; zero ERP reads)."""
    clean_name = (contact_name or "").strip()[:120]
    clean_phone = (phone or "").strip()[:32]
    if not clean_name or not clean_phone:
        frappe.throw("contact_name and phone are required.", frappe.ValidationError)

    payload = {
        "doctype": "Lead",
        "lead_name": clean_name,
        "company_name": (company_name or "").strip()[:140],
        "mobile_no": clean_phone,
        "email_id": (email or "").strip()[:140],
        "source": "Website Enquiry",
        "ws_project_name": (city_state or "").strip()[:140],
        "ws_product_interest": (product_interest or "").strip()[:500],
        "ws_estimated_openings": max(0, int(estimated_openings or 0)),
    }

    def _run() -> dict[str, Any]:
        doc = frappe.get_doc(payload)
        doc.insert(ignore_permissions=True)
        return {"reference_id": doc.name, "status": "received"}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.catalog.submit_enquiry",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
        require_key=False,
    )
