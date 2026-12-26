"""Branch staff directory endpoints backed by Windseal Branch Staff DocType."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import ADMIN_ROLES, READ_ROLES
from windseal_core.utils.gateway import DocQuerySpec, fetch_doc, list_by_spec, upsert_doc

ALLOWED_DEPARTMENTS = ("Sales", "Inventory", "Operations", "Accounts", "Support")
ALLOWED_STATUSES = ("Active", "On Leave", "Inactive")

STAFF_SPEC = DocQuerySpec(
    doctype="Windseal Branch Staff",
    roles=READ_ROLES,
    fields=(
        "name",
        "full_name",
        "email",
        "phone",
        "branch",
        "department",
        "role_title",
        "status",
        "joined_date",
        "modified",
    ),
    search_fields=("name", "full_name", "email", "role_title"),
    branch_field="branch",
    soft_delete_field=None,
    order_by="modified desc",
)


@frappe.whitelist(methods=["GET"])
def list_staff(
    page: int = 1,
    page_size: int = 25,
    branch: str | None = None,
    department: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    """List Windseal branch employees filtered by branch, department, status, or search."""
    return list_by_spec(
        STAFF_SPEC,
        page=page,
        page_size=page_size,
        search=search,
        status=status,
        branch=branch,
        extra_filters={"department": department} if department else None,
    )


@frappe.whitelist(methods=["GET"])
def get_staff(name: str) -> dict[str, Any]:
    """Fetch a single Windseal Branch Staff record."""
    return fetch_doc("Windseal Branch Staff", name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def upsert_staff(
    full_name: str,
    email: str,
    branch: str,
    department: str = "Sales",
    role_title: str = "Branch Executive",
    phone: str = "",
    status: str = "Active",
    joined_date: str | None = None,
    name: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Create or update a Windseal Branch Staff member idempotently."""
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    if not clean_name or not clean_email or not branch:
        frappe.throw("full_name, email, and branch are required.", frappe.ValidationError)
    if department not in ALLOWED_DEPARTMENTS:
        frappe.throw(f"Invalid department: {department}", frappe.ValidationError)
    if status not in ALLOWED_STATUSES:
        frappe.throw(f"Invalid status: {status}", frappe.ValidationError)

    payload: dict[str, Any] = {
        "doctype": "Windseal Branch Staff",
        "full_name": clean_name,
        "email": clean_email,
        "phone": (phone or "").strip(),
        "branch": branch,
        "department": department,
        "role_title": (role_title or "").strip() or "Branch Executive",
        "status": status,
    }
    if joined_date:
        payload["joined_date"] = joined_date

    return upsert_doc(
        "Windseal Branch Staff",
        endpoint="windseal_core.api.v1.staff.upsert_staff",
        roles=ADMIN_ROLES,
        docname=name,
        payload=payload,
        idempotency_key=idempotency_key,
    )
