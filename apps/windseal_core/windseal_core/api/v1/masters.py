"""Paginated master-data endpoints (Customer, Supplier, Item)."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import READ_ROLES, require_roles
from windseal_core.utils.pagination import paginated_envelope, parse_pagination

MASTER_FIELDS: dict[str, list[str]] = {
    "Customer": [
        "name",
        "customer_name",
        "customer_group",
        "territory",
        "gstin",
        "email_id",
        "mobile_no",
        "disabled",
        "sync_state",
        "tally_guid",
        "tally_last_synced_at",
        "modified",
    ],
    "Supplier": [
        "name",
        "supplier_name",
        "supplier_group",
        "gstin",
        "email_id",
        "mobile_no",
        "disabled",
        "sync_state",
        "tally_guid",
        "tally_last_synced_at",
        "modified",
    ],
    "Item": [
        "name",
        "item_code",
        "item_name",
        "item_group",
        "stock_uom",
        "gst_hsn_code",
        "standard_rate",
        "disabled",
        "sync_state",
        "tally_guid",
        "tally_last_synced_at",
        "modified",
    ],
}


def _list_master(
    doctype: str,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    sync_state: str | None = None,
) -> dict[str, Any]:
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters: dict[str, Any] = {"tally_soft_deleted": 0}
    if sync_state:
        filters["sync_state"] = sync_state
    or_filters = None
    if search:
        like = f"%{search.strip()}%"
        or_filters = [["name", "like", like]]

    total = frappe.db.count(doctype, filters=filters)
    rows = frappe.get_all(
        doctype,
        filters=filters,
        or_filters=or_filters,
        fields=MASTER_FIELDS[doctype],
        order_by="modified desc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


@frappe.whitelist(methods=["GET"])
def list_customers(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Customer", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def list_suppliers(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Supplier", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def list_items(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Item", page, page_size, search, sync_state)
