"""Session authentication and capability discovery endpoints for windseal-dashboard."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core.utils.auth import ADMIN_ROLES, READ_ROLES, TALLY_INGEST_ROLES, require_roles

AUTHENTICATED_ROLES = tuple(dict.fromkeys((*ADMIN_ROLES, *READ_ROLES, *TALLY_INGEST_ROLES)))


def _build_session_payload(user: str) -> dict[str, Any]:
    roles = list(frappe.get_roles(user))
    user_doc = frappe.db.get_value("User", user, ["full_name", "email"], as_dict=True) or {}
    settings = frappe.get_single("Windseal Sync Settings")
    ownership = {
        r.entity_type: (r.owner_system or "ERPNext")
        for r in (settings.get("ownership_rules") or [])
    }
    return {
        "user": user,
        "full_name": user_doc.get("full_name") or user,
        "email": user_doc.get("email") or user,
        "roles": roles,
        "is_admin": bool(set(roles).intersection(ADMIN_ROLES)),
        "sync_phase": settings.sync_phase,
        "ownership_rules": ownership,
    }


@frappe.whitelist(allow_guest=True, methods=["POST"])
def login(usr: str, pwd: str) -> dict[str, Any]:
    """Authenticate a Frappe user and return user profile, roles, and ownership rules."""
    clean_usr = (usr or "").strip()
    if not clean_usr or not pwd:
        frappe.throw("Email/username and password are required.", frappe.ValidationError)

    login_mgr = getattr(frappe.local, "login_manager", None)
    if login_mgr is None:
        from frappe.auth import LoginManager

        login_mgr = LoginManager()
    login_mgr.authenticate(user=clean_usr, pwd=pwd)
    login_mgr.post_login()
    return _build_session_payload(frappe.session.user)


@frappe.whitelist(allow_guest=True, methods=["POST"])
def logout() -> dict[str, Any]:
    """Terminate the current Frappe session cleanly."""
    login_mgr = getattr(frappe.local, "login_manager", None)
    if login_mgr is not None:
        login_mgr.logout()
    return {"ok": True}


@frappe.whitelist(methods=["GET"])
def me() -> dict[str, Any]:
    """Return authenticated user profile, roles, and entity write-ownership map."""
    user = require_roles(AUTHENTICATED_ROLES)
    return _build_session_payload(user)
