"""Master-data endpoints (Customer, Supplier, Item) backed by declarative gateway specs."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import ACCOUNTS_ROLES, READ_ROLES
from windseal_core.utils.gateway import DocQuerySpec, fetch_doc, list_by_spec, upsert_doc

MASTER_SPECS: dict[str, DocQuerySpec] = {
    "Customer": DocQuerySpec(
        doctype="Customer",
        roles=READ_ROLES,
        fields=(
            "name", "customer_name", "customer_group", "territory", "gstin",
            "email_id", "mobile_no", "ws_preferred_branch", "ws_credit_tier",
            "disabled", "sync_state", "tally_guid", "tally_last_synced_at", "modified",
        ),
        search_fields=("name", "customer_name", "gstin", "email_id", "mobile_no"),
        branch_field="ws_preferred_branch",
    ),
    "Supplier": DocQuerySpec(
        doctype="Supplier",
        roles=READ_ROLES,
        fields=(
            "name", "supplier_name", "supplier_group", "gstin", "email_id",
            "mobile_no", "disabled", "sync_state", "tally_guid",
            "tally_last_synced_at", "modified",
        ),
        search_fields=("name", "supplier_name", "gstin", "email_id", "mobile_no"),
    ),
    "Item": DocQuerySpec(
        doctype="Item",
        roles=READ_ROLES,
        fields=(
            "name", "item_code", "item_name", "item_group", "stock_uom",
            "gst_hsn_code", "standard_rate", "disabled", "sync_state",
            "tally_guid", "tally_last_synced_at", "modified",
        ),
        search_fields=("name", "item_code", "item_name", "gst_hsn_code"),
    ),
}


@frappe.whitelist(methods=["GET"])
def list_customers(
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    sync_state: str | None = None,
    branch: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        MASTER_SPECS["Customer"],
        page=page,
        page_size=page_size,
        search=search,
        branch=branch,
        extra_filters={"sync_state": sync_state} if sync_state else None,
    )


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
    ws_preferred_branch: str = "",
    ws_credit_tier: str = "Standard",
    name: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "doctype": "Customer",
        "customer_name": customer_name,
        "customer_group": customer_group,
        "territory": territory,
        "customer_type": customer_type,
        "gstin": gstin,
        "email_id": email_id,
        "mobile_no": mobile_no,
        "ws_credit_tier": ws_credit_tier or "Standard",
    }
    if ws_preferred_branch:
        payload["ws_preferred_branch"] = ws_preferred_branch
    return upsert_doc(
        "Customer",
        endpoint="windseal_core.api.v1.masters.upsert_customer",
        roles=ACCOUNTS_ROLES,
        docname=name,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_suppliers(
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    sync_state: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        MASTER_SPECS["Supplier"],
        page=page,
        page_size=page_size,
        search=search,
        extra_filters={"sync_state": sync_state} if sync_state else None,
    )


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
    return upsert_doc(
        "Supplier",
        endpoint="windseal_core.api.v1.masters.upsert_supplier",
        roles=ACCOUNTS_ROLES,
        docname=name,
        payload={
            "doctype": "Supplier",
            "supplier_name": supplier_name,
            "supplier_group": supplier_group,
            "supplier_type": supplier_type,
            "gstin": gstin,
            "email_id": email_id,
            "mobile_no": mobile_no,
        },
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_items(
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    sync_state: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        MASTER_SPECS["Item"],
        page=page,
        page_size=page_size,
        search=search,
        extra_filters={"sync_state": sync_state} if sync_state else None,
    )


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
    return upsert_doc(
        "Item",
        endpoint="windseal_core.api.v1.masters.upsert_item",
        roles=ACCOUNTS_ROLES,
        docname=item_code,
        payload={
            "doctype": "Item",
            "item_code": item_code,
            "item_name": item_name or item_code,
            "item_group": item_group,
            "stock_uom": stock_uom,
            "gst_hsn_code": gst_hsn_code,
            "standard_rate": float(standard_rate or 0.0),
            "is_stock_item": int(bool(is_stock_item)),
        },
        idempotency_key=idempotency_key,
    )
