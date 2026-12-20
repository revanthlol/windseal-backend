"""Transaction & accounting endpoints backed by utils.gateway."""

from __future__ import annotations

import json
from typing import Any

import frappe

from windseal_core.utils.auth import ACCOUNTS_ROLES, READ_ROLES, WRITE_CRM_ROLES
from windseal_core.utils.gateway import fetch_doc, mutate, query_page

TRANSACTION_FIELDS: dict[str, tuple[str, ...]] = {
    "Sales Invoice": (
        "name", "customer", "posting_date", "status", "grand_total",
        "outstanding_amount", "tally_total_amount", "sync_state", "tally_guid", "modified",
    ),
    "Purchase Invoice": (
        "name", "supplier", "bill_no", "posting_date", "status", "grand_total",
        "outstanding_amount", "tally_total_amount", "sync_state", "tally_guid", "modified",
    ),
    "Payment Entry": (
        "name", "payment_type", "party_type", "party", "posting_date", "paid_amount",
        "reference_no", "status", "tally_total_amount", "sync_state", "tally_guid",
    ),
    "Journal Entry": (
        "name", "voucher_type", "posting_date", "total_debit", "total_credit",
        "tally_total_amount", "sync_state", "tally_guid",
    ),
    "Quotation": (
        "name", "party_name", "transaction_date", "status", "grand_total", "sync_state", "modified",
    ),
    "Sales Order": (
        "name", "customer", "transaction_date", "status", "grand_total",
        "per_delivered", "per_billed", "sync_state", "modified",
    ),
}


def _list_tx(
    doctype: str,
    page: int,
    page_size: int,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
    date_field: str = "posting_date",
) -> dict[str, Any]:
    filters: dict[str, Any] = {"tally_soft_deleted": 0}
    if status:
        filters["status"] = status
    if from_date and to_date:
        filters[date_field] = ["between", [from_date, to_date]]
    elif from_date:
        filters[date_field] = [">=", from_date]
    elif to_date:
        filters[date_field] = ["<=", to_date]

    return query_page(
        doctype,
        roles=READ_ROLES,
        fields=TRANSACTION_FIELDS[doctype],
        page=page,
        page_size=page_size,
        filters=filters,
        order_by=f"{date_field} desc, creation desc",
    )


def _create_tx(
    endpoint: str,
    payload: dict[str, Any],
    *,
    roles: tuple[str, ...],
    idempotency_key: str | None,
    extra_fields: tuple[str, ...] = ("status", "grand_total"),
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        doc = frappe.get_doc(payload)
        doc.insert()
        out = {"name": doc.name}
        for field in extra_fields:
            out[field] = getattr(doc, field, None)
        return out

    return mutate(
        roles=roles,
        endpoint=endpoint,
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )


def _parse_rows(rows: str | list[dict[str, Any]], label: str, min_len: int = 1) -> list[dict[str, Any]]:
    parsed = json.loads(rows) if isinstance(rows, str) else rows
    if not parsed or len(parsed) < min_len:
        frappe.throw(f"At least {min_len} {label} row(s) required.", frappe.ValidationError)
    return parsed


@frappe.whitelist(methods=["GET"])
def list_sales_invoices(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Sales Invoice", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_sales_invoice(name: str) -> dict[str, Any]:
    return fetch_doc("Sales Invoice", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_sales_invoice(customer: str, items: str | list[dict[str, Any]], posting_date: str | None = None, due_date: str | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"doctype": "Sales Invoice", "customer": customer, "items": _parse_rows(items, "invoice item")}
    if posting_date:
        payload.update({"posting_date": posting_date, "set_posting_time": 1})
    if due_date:
        payload["due_date"] = due_date
    return _create_tx("windseal_core.api.v1.transactions.create_sales_invoice", payload, roles=ACCOUNTS_ROLES, idempotency_key=idempotency_key)


@frappe.whitelist(methods=["GET"])
def list_purchase_invoices(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Purchase Invoice", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_purchase_invoice(name: str) -> dict[str, Any]:
    return fetch_doc("Purchase Invoice", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_purchase_invoice(supplier: str, items: str | list[dict[str, Any]], bill_no: str = "", posting_date: str | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"doctype": "Purchase Invoice", "supplier": supplier, "items": _parse_rows(items, "purchase item")}
    if bill_no:
        payload["bill_no"] = bill_no
    if posting_date:
        payload.update({"posting_date": posting_date, "set_posting_time": 1})
    return _create_tx("windseal_core.api.v1.transactions.create_purchase_invoice", payload, roles=ACCOUNTS_ROLES, idempotency_key=idempotency_key)


@frappe.whitelist(methods=["GET"])
def list_payment_entries(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Payment Entry", page, page_size, from_date, to_date, status, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_payment_entry(name: str) -> dict[str, Any]:
    return fetch_doc("Payment Entry", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_payment_entry(payment_type: str, party_type: str, party: str, paid_amount: float, posting_date: str | None = None, reference_no: str = "", reference_date: str | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
    if payment_type not in ("Receive", "Pay", "Internal Transfer"):
        frappe.throw("payment_type must be Receive, Pay, or Internal Transfer.", frappe.ValidationError)
    amt = float(paid_amount or 0.0)
    if amt <= 0:
        frappe.throw("paid_amount must be greater than zero.", frappe.ValidationError)
    payload: dict[str, Any] = {
        "doctype": "Payment Entry", "payment_type": payment_type, "party_type": party_type,
        "party": party, "paid_amount": amt, "received_amount": amt,
    }
    if posting_date:
        payload["posting_date"] = posting_date
    if reference_no:
        payload["reference_no"] = reference_no
    if reference_date:
        payload["reference_date"] = reference_date
    return _create_tx("windseal_core.api.v1.transactions.create_payment_entry", payload, roles=ACCOUNTS_ROLES, idempotency_key=idempotency_key, extra_fields=("status", "paid_amount"))


@frappe.whitelist(methods=["GET"])
def list_journal_entries(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None) -> dict[str, Any]:
    return _list_tx("Journal Entry", page, page_size, from_date, to_date, None, "posting_date")


@frappe.whitelist(methods=["GET"])
def get_journal_entry(name: str) -> dict[str, Any]:
    return fetch_doc("Journal Entry", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_journal_entry(accounts: str | list[dict[str, Any]], voucher_type: str = "Journal Entry", posting_date: str | None = None, user_remark: str = "", idempotency_key: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"doctype": "Journal Entry", "voucher_type": voucher_type, "accounts": _parse_rows(accounts, "account", min_len=2), "user_remark": user_remark}
    if posting_date:
        payload["posting_date"] = posting_date
    return _create_tx("windseal_core.api.v1.transactions.create_journal_entry", payload, roles=ACCOUNTS_ROLES, idempotency_key=idempotency_key, extra_fields=("status",))


@frappe.whitelist(methods=["GET"])
def list_quotations(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Quotation", page, page_size, from_date, to_date, status, "transaction_date")


@frappe.whitelist(methods=["GET"])
def get_quotation(name: str) -> dict[str, Any]:
    return fetch_doc("Quotation", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_quotation(party_name: str, items: str | list[dict[str, Any]], quotation_to: str = "Customer", transaction_date: str | None = None, valid_till: str | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"doctype": "Quotation", "quotation_to": quotation_to, "party_name": party_name, "items": _parse_rows(items, "quotation item")}
    if transaction_date:
        payload["transaction_date"] = transaction_date
    if valid_till:
        payload["valid_till"] = valid_till
    return _create_tx("windseal_core.api.v1.transactions.create_quotation", payload, roles=WRITE_CRM_ROLES, idempotency_key=idempotency_key)


@frappe.whitelist(methods=["GET"])
def list_sales_orders(page: int = 1, page_size: int = 25, from_date: str | None = None, to_date: str | None = None, status: str | None = None) -> dict[str, Any]:
    return _list_tx("Sales Order", page, page_size, from_date, to_date, status, "transaction_date")


@frappe.whitelist(methods=["GET"])
def get_sales_order(name: str) -> dict[str, Any]:
    return fetch_doc("Sales Order", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_sales_order(customer: str, delivery_date: str, items: str | list[dict[str, Any]], transaction_date: str | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"doctype": "Sales Order", "customer": customer, "delivery_date": delivery_date, "items": _parse_rows(items, "sales order item")}
    if transaction_date:
        payload["transaction_date"] = transaction_date
    return _create_tx("windseal_core.api.v1.transactions.create_sales_order", payload, roles=WRITE_CRM_ROLES, idempotency_key=idempotency_key)
