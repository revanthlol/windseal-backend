"""Role & integration access helpers."""

from __future__ import annotations

from collections.abc import Iterable

ADMIN_ROLES = ("System Manager", "Windseal Admin")
TALLY_INGEST_ROLES = ("System Manager", "Windseal Admin", "Windseal Tally Agent")
READ_ROLES = (
    "System Manager",
    "Windseal Admin",
    "Windseal Sales",
    "Windseal Accounts",
    "Windseal Auditor",
    "Windseal n8n Automation",
)
WRITE_CRM_ROLES = ("System Manager", "Windseal Admin", "Windseal Sales")
ACCOUNTS_ROLES = ("System Manager", "Windseal Admin", "Windseal Accounts")


def require_roles(allowed: Iterable[str]) -> str:
    """Assert the current Frappe user holds at least one role in `allowed`."""
    import frappe

    user = frappe.session.user
    if not user or user == "Guest":
        frappe.throw("Authentication required.", frappe.AuthenticationError)

    user_roles = set(frappe.get_roles(user))
    if not user_roles.intersection(allowed):
        frappe.throw("You do not have permission for this endpoint.", frappe.PermissionError)
    return user
