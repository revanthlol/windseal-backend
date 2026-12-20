"""CRM endpoints bridged to ERPNext Lead / Customer / Quotation via utils.gateway."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import READ_ROLES, WRITE_CRM_ROLES
from windseal_core.utils.gateway import fetch_doc, mutate, query_page

LEAD_FIELDS = ("name", "lead_name", "company_name", "email_id", "mobile_no", "status", "source", "modified")
LEAD_SEARCH_FIELDS = ("lead_name", "company_name", "email_id", "mobile_no")
ALLOWED_LEAD_STATUSES = {
    "Lead", "Open", "Replied", "Opportunity", "Quotation",
    "Lost Quotation", "Interested", "Converted", "Do Not Contact",
}


@frappe.whitelist(methods=["GET"])
def list_leads(page: int = 1, page_size: int = 25, status: str | None = None, search: str | None = None) -> dict[str, Any]:
    return query_page(
        "Lead",
        roles=READ_ROLES,
        fields=LEAD_FIELDS,
        page=page,
        page_size=page_size,
        filters={"status": status} if status else {},
        search=search,
        search_fields=LEAD_SEARCH_FIELDS,
    )


@frappe.whitelist(methods=["GET"])
def get_lead(name: str) -> dict[str, Any]:
    return fetch_doc("Lead", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def create_lead(
    lead_name: str,
    company_name: str = "",
    email_id: str = "",
    mobile_no: str = "",
    source: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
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

    return mutate(
        roles=WRITE_CRM_ROLES,
        endpoint="windseal_core.api.v1.crm.create_lead",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def update_lead_status(name: str, status: str, idempotency_key: str | None = None) -> dict[str, Any]:
    if status not in ALLOWED_LEAD_STATUSES:
        frappe.throw(f"Invalid Lead status: {status}", frappe.ValidationError)

    def _run() -> dict[str, Any]:
        doc = frappe.get_doc("Lead", name)
        doc.status = status
        doc.save()
        return {"name": doc.name, "status": doc.status}

    return mutate(
        roles=WRITE_CRM_ROLES,
        endpoint="windseal_core.api.v1.crm.update_lead_status",
        payload={"name": name, "status": status},
        handler=_run,
        idempotency_key=idempotency_key,
    )
