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
) -> dict[str, Any]:
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters = {"status": status} if status else {}
    total = frappe.db.count("Lead", filters=filters)
    rows = frappe.get_all(
        "Lead",
        filters=filters,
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
