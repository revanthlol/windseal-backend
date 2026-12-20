"""Paginated transaction & accounting list endpoints."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import READ_ROLES, require_roles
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


@frappe.whitelist(methods=["GET"])
def list_sales_invoices(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Sales Invoice", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def list_purchase_invoices(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Purchase Invoice", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def list_payment_entries(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Payment Entry", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def list_journal_entries(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None) -> dict[str, Any]:
    return _list_tx("Journal Entry", page, page_size, from_date, to_date, None, "posting_date")


@frappe.whitelist(methods=["GET"])
def list_quotations(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Quotation", page, page_size, from_date, to_date, status, "transaction_date")


@frappe.whitelist(methods=["GET"])
def list_sales_orders(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Sales Order", page, page_size, from_date, to_date, status, "transaction_date")
