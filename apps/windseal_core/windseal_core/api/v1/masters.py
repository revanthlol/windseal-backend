"""Master-data endpoints (Customer, Supplier, Item) backed by utils.gateway."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import ACCOUNTS_ROLES, READ_ROLES
from windseal_core.utils.gateway import fetch_doc, mutate, query_page

MASTER_FIELDS: dict[str, tuple[str, ...]] = {
    "Customer": (
        "name", "customer_name", "customer_group", "territory", "gstin",
        "email_id", "mobile_no", "disabled", "sync_state", "tally_guid",
        "tally_last_synced_at", "modified",
    ),
    "Supplier": (
        "name", "supplier_name", "supplier_group", "gstin", "email_id",
        "mobile_no", "disabled", "sync_state", "tally_guid",
        "tally_last_synced_at", "modified",
    ),
    "Item": (
        "name", "item_code", "item_name", "item_group", "stock_uom",
        "gst_hsn_code", "standard_rate", "disabled", "sync_state",
        "tally_guid", "tally_last_synced_at", "modified",
    ),
}

SEARCH_FIELDS: dict[str, tuple[str, ...]] = {
    "Customer": ("name", "customer_name", "gstin", "email_id", "mobile_no"),
    "Supplier": ("name", "supplier_name", "gstin", "email_id", "mobile_no"),
    "Item": ("name", "item_code", "item_name", "gst_hsn_code"),
}


def _list_master(doctype: str, page: int, page_size: int, search: str | None, sync_state: str | None) -> dict[str, Any]:
    filters: dict[str, Any] = {"tally_soft_deleted": 0}
    if sync_state:
        filters["sync_state"] = sync_state
    return query_page(
        doctype,
        roles=READ_ROLES,
        fields=MASTER_FIELDS[doctype],
        page=page,
        page_size=page_size,
        filters=filters,
        search=search,
        search_fields=SEARCH_FIELDS[doctype],
    )


def _upsert(doctype: str, endpoint: str, docname: str | None, payload: dict[str, Any], idempotency_key: str | None) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        if docname and frappe.db.exists(doctype, docname):
            doc = frappe.get_doc(doctype, docname)
            doc.update(payload)
            doc.save()
            return {"name": doc.name, "action": "updated"}
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "action": "created"}

    return mutate(
        roles=ACCOUNTS_ROLES,
        endpoint=endpoint,
        payload={**payload, "name": docname},
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_customers(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Customer", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def get_customer(name: str) -> dict[str, Any]:
    return fetch_doc("Customer", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def upsert_customer(
    customer_name: str,
    customer_group: str = "All Customer Groups",
    territory: str = "All Territories",
    customer_type: str = "Company",
    gstin: str = "",
    email_id: str = "",
    mobile_no: str = "",
    name: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    return _upsert(
        "Customer",
        "windseal_core.api.v1.masters.upsert_customer",
        name,
        {
            "doctype": "Customer",
            "customer_name": customer_name,
            "customer_group": customer_group,
            "territory": territory,
            "customer_type": customer_type,
            "gstin": gstin,
            "email_id": email_id,
            "mobile_no": mobile_no,
        },
        idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_suppliers(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Supplier", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def get_supplier(name: str) -> dict[str, Any]:
    return fetch_doc("Supplier", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def upsert_supplier(
    supplier_name: str,
    supplier_group: str = "All Supplier Groups",
    supplier_type: str = "Company",
    gstin: str = "",
    email_id: str = "",
    mobile_no: str = "",
    name: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    return _upsert(
        "Supplier",
        "windseal_core.api.v1.masters.upsert_supplier",
        name,
        {
            "doctype": "Supplier",
            "supplier_name": supplier_name,
            "supplier_group": supplier_group,
            "supplier_type": supplier_type,
            "gstin": gstin,
            "email_id": email_id,
            "mobile_no": mobile_no,
        },
        idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_items(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Item", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def get_item(name: str) -> dict[str, Any]:
    return fetch_doc("Item", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def upsert_item(
    item_code: str,
    item_name: str = "",
    item_group: str = "All Item Groups",
    stock_uom: str = "Nos",
    gst_hsn_code: str = "",
    standard_rate: float = 0.0,
    is_stock_item: int = 1,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    return _upsert(
        "Item",
        "windseal_core.api.v1.masters.upsert_item",
        item_code,
        {
            "doctype": "Item",
            "item_code": item_code,
            "item_name": item_name or item_code,
            "item_group": item_group,
            "stock_uom": stock_uom,
            "gst_hsn_code": gst_hsn_code,
            "standard_rate": float(standard_rate or 0.0),
            "is_stock_item": int(bool(is_stock_item)),
        },
        idempotency_key,
    )
