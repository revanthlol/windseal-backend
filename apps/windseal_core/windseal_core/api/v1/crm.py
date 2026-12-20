"""CRM endpoints bridged to ERPNext Lead / Customer / Quotation."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import READ_ROLES, WRITE_CRM_ROLES, require_roles
from windseal_core.utils.idempotency import execute_idempotent
from windseal_core.utils.pagination import paginated_envelope, parse_pagination


@frappe.whitelist(methods=["GET"])
def list_leads(
    page: int = 1,
    page_size: int = 25,
    status: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters = {"status": status} if status else {}
    or_filters = None
    if search and search.strip():
        like = f"%{search.strip()}%"
        or_filters = [
            ["lead_name", "like", like],
            ["company_name", "like", like],
            ["email_id", "like", like],
            ["mobile_no", "like", like],
        ]

    if or_filters:
        total = len(
            frappe.get_all(
                "Lead",
                filters=filters,
                or_filters=or_filters,
                pluck="name",
                limit_page_length=0,
            )
        )
    else:
        total = frappe.db.count("Lead", filters=filters)

    rows = frappe.get_all(
        "Lead",
        filters=filters,
        or_filters=or_filters,
        fields=[
            "name",
            "lead_name",
            "company_name",
            "email_id",
            "mobile_no",
            "status",
            "source",
            "modified",
        ],
        order_by="modified desc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


@frappe.whitelist(methods=["GET"])
def get_lead(name: str) -> dict[str, Any]:
    require_roles(READ_ROLES)
    if not name or not frappe.db.exists("Lead", name):
        frappe.throw(f"Lead '{name}' not found.", frappe.DoesNotExistError)
    return frappe.get_doc("Lead", name).as_dict()


@frappe.whitelist(methods=["POST"])
def create_lead(
    lead_name: str,
    company_name: str = "",
    email_id: str = "",
    mobile_no: str = "",
    source: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Create a Lead idempotently (triggers n8n alert webhook via hooks.py)."""
    require_roles(WRITE_CRM_ROLES)
    payload = {
        "doctype": "Lead",
        "lead_name": lead_name,
        "company_name": company_name,
        "email_id": email_id,
        "mobile_no": mobile_no,
        "source": source,
    }

    def _run() -> dict[str, Any]:
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "status": doc.status}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.crm.create_lead",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def update_lead_status(
    name: str,
    status: str,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Update a Lead's pipeline status idempotently."""
    require_roles(WRITE_CRM_ROLES)
    allowed = {"Lead", "Open", "Replied", "Opportunity", "Quotation", "Lost Quotation", "Interested", "Converted", "Do Not Contact"}
    if status not in allowed:
        frappe.throw(f"Invalid Lead status: {status}")

    payload = {"name": name, "status": status}

    def _run() -> dict[str, Any]:
        doc = frappe.get_doc("Lead", name)
        doc.status = status
        doc.save()
        return {"name": doc.name, "status": doc.status}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.crm.update_lead_status",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )
