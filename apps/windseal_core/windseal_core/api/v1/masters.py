"""Master-data endpoints (Customer, Supplier, Item) with accurate search pagination."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import ACCOUNTS_ROLES, READ_ROLES, require_roles
from windseal_core.utils.idempotency import execute_idempotent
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

SEARCH_FIELDS: dict[str, tuple[str, ...]] = {
    "Customer": ("name", "customer_name", "gstin", "email_id", "mobile_no"),
    "Supplier": ("name", "supplier_name", "gstin", "email_id", "mobile_no"),
    "Item": ("name", "item_code", "item_name", "gst_hsn_code"),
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
    if search and search.strip():
        like = f"%{search.strip()}%"
        or_filters = [[f, "like", like] for f in SEARCH_FIELDS[doctype]]

    if or_filters:
        # frappe.db.count ignores or_filters; use get_all(pluck='name') for accurate total.
        total = len(
            frappe.get_all(
                doctype,
                filters=filters,
                or_filters=or_filters,
                pluck="name",
                limit_page_length=0,
            )
        )
    else:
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


def _get_master(doctype: str, name: str) -> dict[str, Any]:
    require_roles(READ_ROLES)
    if not name or not frappe.db.exists(doctype, name):
        frappe.throw(f"{doctype} '{name}' not found.", frappe.DoesNotExistError)
    doc = frappe.get_doc(doctype, name)
    return doc.as_dict()


@frappe.whitelist(methods=["GET"])
def list_customers(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Customer", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def get_customer(name: str) -> dict[str, Any]:
    return _get_master("Customer", name)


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
    require_roles(ACCOUNTS_ROLES)
    payload = {
        "doctype": "Customer",
        "customer_name": customer_name,
        "customer_group": customer_group,
        "territory": territory,
        "customer_type": customer_type,
        "gstin": gstin,
        "email_id": email_id,
        "mobile_no": mobile_no,
    }

    def _run() -> dict[str, Any]:
        if name and frappe.db.exists("Customer", name):
            doc = frappe.get_doc("Customer", name)
            doc.update(payload)
            doc.save()
            return {"name": doc.name, "action": "updated"}
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "action": "created"}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.masters.upsert_customer",
        payload={**payload, "name": name},
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_suppliers(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Supplier", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def get_supplier(name: str) -> dict[str, Any]:
    return _get_master("Supplier", name)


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
    require_roles(ACCOUNTS_ROLES)
    payload = {
        "doctype": "Supplier",
        "supplier_name": supplier_name,
        "supplier_group": supplier_group,
        "supplier_type": supplier_type,
        "gstin": gstin,
        "email_id": email_id,
        "mobile_no": mobile_no,
    }

    def _run() -> dict[str, Any]:
        if name and frappe.db.exists("Supplier", name):
            doc = frappe.get_doc("Supplier", name)
            doc.update(payload)
            doc.save()
            return {"name": doc.name, "action": "updated"}
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "action": "created"}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.masters.upsert_supplier",
        payload={**payload, "name": name},
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_items(page: int = 1, page_size: int = 25, search: str | None = None, sync_state: str | None = None) -> dict[str, Any]:
    return _list_master("Item", page, page_size, search, sync_state)


@frappe.whitelist(methods=["GET"])
def get_item(name: str) -> dict[str, Any]:
    return _get_master("Item", name)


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
    require_roles(ACCOUNTS_ROLES)
    payload = {
        "doctype": "Item",
        "item_code": item_code,
        "item_name": item_name or item_code,
        "item_group": item_group,
        "stock_uom": stock_uom,
        "gst_hsn_code": gst_hsn_code,
        "standard_rate": float(standard_rate or 0.0),
        "is_stock_item": int(bool(is_stock_item)),
    }

    def _run() -> dict[str, Any]:
        if frappe.db.exists("Item", item_code):
            doc = frappe.get_doc("Item", item_code)
            doc.update(payload)
            doc.save()
            return {"name": doc.name, "action": "updated"}
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "action": "created"}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.masters.upsert_item",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )
