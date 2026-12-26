"""CRM endpoints bridged to ERPNext Lead / Customer / Quotation via utils.gateway."""

from __future__ import annotations

import re
from typing import Any

import frappe

from windseal_core.utils.auth import READ_ROLES, WRITE_CRM_ROLES
from windseal_core.utils.gateway import DocQuerySpec, fetch_doc, list_by_spec, mutate

LEAD_FIELDS = ("name", "lead_name", "company_name", "email_id", "mobile_no", "status", "utm_source", "modified")
LEAD_SEARCH_FIELDS = ("lead_name", "company_name", "email_id", "mobile_no")
ALLOWED_LEAD_STATUSES = {
    "Lead", "Open", "Replied", "Opportunity", "Quotation",
    "Lost Quotation", "Interested", "Converted", "Do Not Contact",
}

LEAD_SPEC = DocQuerySpec(
    doctype="Lead",
    roles=READ_ROLES,
    fields=LEAD_FIELDS,
    search_fields=LEAD_SEARCH_FIELDS,
    soft_delete_field=None,
)


def ensure_utm_source(source: str | None) -> str | None:
    """Idempotently ensure an ERPNext v16 `UTM Source` link target exists."""
    clean = (source or "").strip()[:140]
    if not clean:
        return None
    try:
        if frappe.db.exists("DocType", "UTM Source") and not frappe.db.exists("UTM Source", clean):
            slug = re.sub(r"[^a-z0-9]+", "-", clean.lower()).strip("-") or "source"
            frappe.get_doc({"doctype": "UTM Source", "name": clean, "slug": slug}).insert(ignore_permissions=True)
    except Exception:
        pass
    return clean


@frappe.whitelist(methods=["GET"])
def list_leads(page: int = 1, page_size: int = 25, status: str | None = None, search: str | None = None) -> dict[str, Any]:
    return list_by_spec(LEAD_SPEC, page=page, page_size=page_size, status=status, search=search)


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
    payload: dict[str, Any] = {
        "doctype": "Lead",
        "lead_name": lead_name,
        "company_name": company_name,
        "email_id": email_id,
        "mobile_no": mobile_no,
    }
    if source:
        payload["utm_source"] = source

    def _run() -> dict[str, Any]:
        if payload.get("utm_source"):
            ensure_utm_source(payload["utm_source"])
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
