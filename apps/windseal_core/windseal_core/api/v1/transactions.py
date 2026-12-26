"""Transaction & accounting endpoints backed by declarative gateway specs."""

from __future__ import annotations

import json
from typing import Any

import frappe

from windseal_core.utils.auth import ACCOUNTS_ROLES, READ_ROLES, WRITE_CRM_ROLES
from windseal_core.utils.gateway import DocQuerySpec, create_doc, fetch_doc, list_by_spec

TX_SPECS: dict[str, DocQuerySpec] = {
    "Sales Invoice": DocQuerySpec(
        doctype="Sales Invoice",
        roles=READ_ROLES,
        fields=(
            "name", "customer", "posting_date", "due_date", "status", "grand_total",
            "outstanding_amount", "ws_dispatch_branch", "tally_total_amount",
            "sync_state", "tally_guid", "modified",
        ),
        search_fields=("name", "customer"),
        date_field="posting_date",
        branch_field="ws_dispatch_branch",
        order_by="posting_date desc, creation desc",
    ),
    "Purchase Invoice": DocQuerySpec(
        doctype="Purchase Invoice",
        roles=READ_ROLES,
        fields=(
            "name", "supplier", "bill_no", "posting_date", "status", "grand_total",
            "outstanding_amount", "tally_total_amount", "sync_state", "tally_guid", "modified",
        ),
        search_fields=("name", "supplier", "bill_no"),
        date_field="posting_date",
        order_by="posting_date desc, creation desc",
    ),
    "Payment Entry": DocQuerySpec(
        doctype="Payment Entry",
        roles=READ_ROLES,
        fields=(
            "name", "payment_type", "party_type", "party", "posting_date", "paid_amount",
            "mode_of_payment", "reference_no", "ws_dispatch_branch", "status",
            "tally_total_amount", "sync_state", "tally_guid",
        ),
        search_fields=("name", "party", "reference_no"),
        date_field="posting_date",
        branch_field="ws_dispatch_branch",
        order_by="posting_date desc, creation desc",
    ),
    "Journal Entry": DocQuerySpec(
        doctype="Journal Entry",
        roles=READ_ROLES,
        fields=(
            "name", "voucher_type", "posting_date", "total_debit", "total_credit",
            "tally_total_amount", "sync_state", "tally_guid",
        ),
        search_fields=("name", "voucher_type"),
        date_field="posting_date",
        order_by="posting_date desc, creation desc",
    ),
    "Quotation": DocQuerySpec(
        doctype="Quotation",
        roles=READ_ROLES,
        fields=(
            "name", "party_name", "transaction_date", "status", "grand_total",
            "ws_dispatch_branch", "sync_state", "modified",
        ),
        search_fields=("name", "party_name"),
        date_field="transaction_date",
        branch_field="ws_dispatch_branch",
        order_by="transaction_date desc, creation desc",
    ),
    "Sales Order": DocQuerySpec(
        doctype="Sales Order",
        roles=READ_ROLES,
        fields=(
            "name", "customer", "transaction_date", "status", "grand_total",
            "per_delivered", "per_billed", "ws_dispatch_branch", "sync_state", "modified",
        ),
        search_fields=("name", "customer"),
        date_field="transaction_date",
        branch_field="ws_dispatch_branch",
        order_by="transaction_date desc, creation desc",
    ),
}


def _parse_rows(rows: str | list[dict[str, Any]], label: str, min_len: int = 1) -> list[dict[str, Any]]:
    parsed = json.loads(rows) if isinstance(rows, str) else rows
    if not parsed or len(parsed) < min_len:
        frappe.throw(f"At least {min_len} {label} row(s) required.", frappe.ValidationError)
    return parsed


@frappe.whitelist(methods=["GET"])
def list_sales_invoices(
    page: int = 1,
    page_size: int = 25,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
    branch: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        TX_SPECS["Sales Invoice"],
        page=page,
        page_size=page_size,
        from_date=from_date,
        to_date=to_date,
        status=status,
        branch=branch,
        search=search,
    )


@frappe.whitelist(methods=["GET"])
def get_sales_invoice(name: str) -> dict[str, Any]:
    return fetch_doc("Sales Invoice", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_sales_invoice(
    customer: str,
    items: str | list[dict[str, Any]],
    posting_date: str | None = None,
    due_date: str | None = None,
    ws_dispatch_branch: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "doctype": "Sales Invoice",
        "customer": customer,
        "items": _parse_rows(items, "invoice item"),
    }
    if posting_date:
        payload.update({"posting_date": posting_date, "set_posting_time": 1})
    if due_date:
        payload["due_date"] = due_date
    if ws_dispatch_branch:
        payload["ws_dispatch_branch"] = ws_dispatch_branch
    return create_doc(
        "windseal_core.api.v1.transactions.create_sales_invoice",
        payload,
        roles=ACCOUNTS_ROLES,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_purchase_invoices(
    page: int = 1,
    page_size: int = 25,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        TX_SPECS["Purchase Invoice"],
        page=page,
        page_size=page_size,
        from_date=from_date,
        to_date=to_date,
        status=status,
    )


@frappe.whitelist(methods=["GET"])
def get_purchase_invoice(name: str) -> dict[str, Any]:
    return fetch_doc("Purchase Invoice", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_purchase_invoice(
    supplier: str,
    items: str | list[dict[str, Any]],
    bill_no: str = "",
    posting_date: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "doctype": "Purchase Invoice",
        "supplier": supplier,
        "items": _parse_rows(items, "purchase item"),
    }
    if bill_no:
        payload["bill_no"] = bill_no
    if posting_date:
        payload.update({"posting_date": posting_date, "set_posting_time": 1})
    return create_doc(
        "windseal_core.api.v1.transactions.create_purchase_invoice",
        payload,
        roles=ACCOUNTS_ROLES,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_payment_entries(
    page: int = 1,
    page_size: int = 25,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
    branch: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        TX_SPECS["Payment Entry"],
        page=page,
        page_size=page_size,
        from_date=from_date,
        to_date=to_date,
        status=status,
        branch=branch,
        search=search,
    )


@frappe.whitelist(methods=["GET"])
def get_payment_entry(name: str) -> dict[str, Any]:
    return fetch_doc("Payment Entry", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_payment_entry(
    payment_type: str,
    party_type: str,
    party: str,
    paid_amount: float,
    posting_date: str | None = None,
    mode_of_payment: str = "",
    reference_no: str = "",
    reference_date: str | None = None,
    ws_dispatch_branch: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if payment_type not in ("Receive", "Pay", "Internal Transfer"):
        frappe.throw("payment_type must be Receive, Pay, or Internal Transfer.", frappe.ValidationError)
    amt = float(paid_amount or 0.0)
    if amt <= 0:
        frappe.throw("paid_amount must be greater than zero.", frappe.ValidationError)
    payload: dict[str, Any] = {
        "doctype": "Payment Entry",
        "payment_type": payment_type,
        "party_type": party_type,
        "party": party,
        "paid_amount": amt,
        "received_amount": amt,
    }
    if posting_date:
        payload["posting_date"] = posting_date
    if mode_of_payment:
        payload["mode_of_payment"] = mode_of_payment
    if reference_no:
        payload["reference_no"] = reference_no
    if reference_date:
        payload["reference_date"] = reference_date
    if ws_dispatch_branch:
        payload["ws_dispatch_branch"] = ws_dispatch_branch
    return create_doc(
        "windseal_core.api.v1.transactions.create_payment_entry",
        payload,
        roles=ACCOUNTS_ROLES,
        idempotency_key=idempotency_key,
        extra_fields=("status", "paid_amount"),
    )


@frappe.whitelist(methods=["GET"])
def list_journal_entries(
    page: int = 1,
    page_size: int = 25,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        TX_SPECS["Journal Entry"],
        page=page,
        page_size=page_size,
        from_date=from_date,
        to_date=to_date,
    )


@frappe.whitelist(methods=["GET"])
def get_journal_entry(name: str) -> dict[str, Any]:
    return fetch_doc("Journal Entry", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_journal_entry(
    accounts: str | list[dict[str, Any]],
    voucher_type: str = "Journal Entry",
    posting_date: str | None = None,
    user_remark: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "doctype": "Journal Entry",
        "voucher_type": voucher_type,
        "accounts": _parse_rows(accounts, "account", min_len=2),
        "user_remark": user_remark,
    }
    if posting_date:
        payload["posting_date"] = posting_date
    return create_doc(
        "windseal_core.api.v1.transactions.create_journal_entry",
        payload,
        roles=ACCOUNTS_ROLES,
        idempotency_key=idempotency_key,
        extra_fields=("status",),
    )


@frappe.whitelist(methods=["GET"])
def list_quotations(
    page: int = 1,
    page_size: int = 25,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
    branch: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        TX_SPECS["Quotation"],
        page=page,
        page_size=page_size,
        from_date=from_date,
        to_date=to_date,
        status=status,
        branch=branch,
        search=search,
    )


@frappe.whitelist(methods=["GET"])
def get_quotation(name: str) -> dict[str, Any]:
    return fetch_doc("Quotation", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_quotation(
    party_name: str,
    items: str | list[dict[str, Any]],
    quotation_to: str = "Customer",
    transaction_date: str | None = None,
    valid_till: str | None = None,
    ws_dispatch_branch: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "doctype": "Quotation",
        "quotation_to": quotation_to,
        "party_name": party_name,
        "items": _parse_rows(items, "quotation item"),
    }
    if transaction_date:
        payload["transaction_date"] = transaction_date
    if valid_till:
        payload["valid_till"] = valid_till
    if ws_dispatch_branch:
        payload["ws_dispatch_branch"] = ws_dispatch_branch
    return create_doc(
        "windseal_core.api.v1.transactions.create_quotation",
        payload,
        roles=WRITE_CRM_ROLES,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_sales_orders(
    page: int = 1,
    page_size: int = 25,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
    branch: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    return list_by_spec(
        TX_SPECS["Sales Order"],
        page=page,
        page_size=page_size,
        from_date=from_date,
        to_date=to_date,
        status=status,
        branch=branch,
        search=search,
    )


@frappe.whitelist(methods=["GET"])
def get_sales_order(name: str) -> dict[str, Any]:
    return fetch_doc("Sales Order", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_sales_order(
    customer: str,
    delivery_date: str,
    items: str | list[dict[str, Any]],
    transaction_date: str | None = None,
    ws_dispatch_branch: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "doctype": "Sales Order",
        "customer": customer,
        "delivery_date": delivery_date,
        "items": _parse_rows(items, "sales order item"),
    }
    if transaction_date:
        payload["transaction_date"] = transaction_date
    if ws_dispatch_branch:
        payload["ws_dispatch_branch"] = ws_dispatch_branch
    return create_doc(
        "windseal_core.api.v1.transactions.create_sales_order",
        payload,
        roles=WRITE_CRM_ROLES,
        idempotency_key=idempotency_key,
    )
