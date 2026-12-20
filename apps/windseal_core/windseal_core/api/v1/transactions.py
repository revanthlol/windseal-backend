"""Paginated transaction & accounting endpoints (list + detail + ERP-native creation)."""

from __future__ import annotations

import json
from typing import Any

import frappe

from windseal_core.utils.auth import READ_ROLES, WRITE_CRM_ROLES, require_roles
from windseal_core.utils.idempotency import execute_idempotent
from windseal_core.utils.pagination import paginated_envelope, parse_pagination

TRANSACTION_FIELDS: dict[str, list[str]] = {
    "Sales Invoice": [
        "name",
        "customer",
        "posting_date",
        "status",
        "grand_total",
        "outstanding_amount",
        "tally_total_amount",
        "sync_state",
        "tally_guid",
        "modified",
    ],
    "Purchase Invoice": [
        "name",
        "supplier",
        "bill_no",
        "posting_date",
        "status",
        "grand_total",
        "outstanding_amount",
        "tally_total_amount",
        "sync_state",
        "tally_guid",
        "modified",
    ],
    "Payment Entry": [
        "name",
        "payment_type",
        "party_type",
        "party",
        "posting_date",
        "paid_amount",
        "reference_no",
        "status",
        "tally_total_amount",
        "sync_state",
        "tally_guid",
    ],
    "Journal Entry": [
        "name",
        "voucher_type",
        "posting_date",
        "total_debit",
        "total_credit",
        "tally_total_amount",
        "sync_state",
        "tally_guid",
    ],
    "Quotation": [
        "name",
        "party_name",
        "transaction_date",
        "status",
        "grand_total",
        "sync_state",
        "modified",
    ],
    "Sales Order": [
        "name",
        "customer",
        "transaction_date",
        "status",
        "grand_total",
        "per_delivered",
        "per_billed",
        "sync_state",
        "modified",
    ],
}


def _list_tx(
    doctype: str,
    page: int = 1,
    page_size: int = 25,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
    date_field: str = "posting_date",
) -> dict[str, Any]:
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters: dict[str, Any] = {"tally_soft_deleted": 0}
    if status:
        filters["status"] = status
    if from_date and to_date:
        filters[date_field] = ["between", [from_date, to_date]]
    elif from_date:
        filters[date_field] = [">=", from_date]
    elif to_date:
        filters[date_field] = ["<=", to_date]

    total = frappe.db.count(doctype, filters=filters)
    rows = frappe.get_all(
        doctype,
        filters=filters,
        fields=TRANSACTION_FIELDS[doctype],
        order_by=f"{date_field} desc, creation desc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


def _get_tx(doctype: str, name: str) -> dict[str, Any]:
    require_roles(READ_ROLES)
    if not name or not frappe.db.exists(doctype, name):
        frappe.throw(f"{doctype} '{name}' not found.", frappe.DoesNotExistError)
    return frappe.get_doc(doctype, name).as_dict()


@frappe.whitelist(methods=["GET"])
def list_sales_invoices(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Sales Invoice", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_sales_invoice(name: str) -> dict[str, Any]:
    return _get_tx("Sales Invoice", name)


@frappe.whitelist(methods=["GET"])
def list_purchase_invoices(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Purchase Invoice", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_purchase_invoice(name: str) -> dict[str, Any]:
    return _get_tx("Purchase Invoice", name)


@frappe.whitelist(methods=["GET"])
def list_payment_entries(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Payment Entry", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_payment_entry(name: str) -> dict[str, Any]:
    return _get_tx("Payment Entry", name)


@frappe.whitelist(methods=["GET"])
def list_journal_entries(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None) -> dict[str, Any]:
    return _list_tx("Journal Entry", page, page_size, from_date, to_date, None, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_journal_entry(name: str) -> dict[str, Any]:
    return _get_tx("Journal Entry", name)


@frappe.whitelist(methods=["GET"])
def list_quotations(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Quotation", page, page_size, from_date, to_date, status, "transaction_date")


@frappe.whitelist(methods=["GET"])
def get_quotation(name: str) -> dict[str, Any]:
    return _get_tx("Quotation", name)


@frappe.whitelist(methods=["POST"])
def create_quotation(
    party_name: str,
    items: str | list[dict[str, Any]],
    quotation_to: str = "Customer",
    transaction_date: str | None = None,
    valid_till: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Create a draft ERPNext Quotation idempotently."""
    require_roles(WRITE_CRM_ROLES)
    parsed_items = json.loads(items) if isinstance(items, str) else items
    if not parsed_items:
        frappe.throw("At least one quotation item is required.")

    payload: dict[str, Any] = {
        "doctype": "Quotation",
        "quotation_to": quotation_to,
        "party_name": party_name,
        "items": parsed_items,
    }
    if transaction_date:
        payload["transaction_date"] = transaction_date
    if valid_till:
        payload["valid_till"] = valid_till

    def _run() -> dict[str, Any]:
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "status": doc.status, "grand_total": doc.grand_total}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.transactions.create_quotation",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_sales_orders(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Sales Order", page, page_size, from_date, to_date, status, "transaction_date")


@frappe.whitelist(methods=["GET"])
def get_sales_order(name: str) -> dict[str, Any]:
    return _get_tx("Sales Order", name)


@frappe.whitelist(methods=["POST"])
def create_sales_order(
    customer: str,
    delivery_date: str,
    items: str | list[dict[str, Any]],
    transaction_date: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Create a draft ERPNext Sales Order idempotently."""
    require_roles(WRITE_CRM_ROLES)
    parsed_items = json.loads(items) if isinstance(items, str) else items
    if not parsed_items:
        frappe.throw("At least one sales order item is required.")

    payload: dict[str, Any] = {
        "doctype": "Sales Order",
        "customer": customer,
        "delivery_date": delivery_date,
        "items": parsed_items,
    }
    if transaction_date:
        payload["transaction_date"] = transaction_date

    def _run() -> dict[str, Any]:
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "status": doc.status, "grand_total": doc.grand_total}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.transactions.create_sales_order",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )
