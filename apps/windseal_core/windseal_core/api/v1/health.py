"""Health & readiness endpoints."""

from __future__ import annotations

from typing import Any

import frappe

from windseal_core import __version__
from windseal_core.utils.auth import READ_ROLES, require_roles


@frappe.whitelist(allow_guest=True, methods=["GET"])
def ping() -> dict[str, Any]:
    """Lightweight liveness check for uptime monitors and Caddy health checks."""
    return {
        "status": "ok",
        "service": "windseal_core",
        "version": __version__,
    }


@frappe.whitelist(methods=["GET"])
def status() -> dict[str, Any]:
    """Authenticated readiness probe checking MariaDB and sync settings."""
    require_roles(READ_ROLES)
    db_ok = True
    try:
        frappe.db.sql("SELECT 1")
    except Exception:
        db_ok = False

    settings = frappe.get_single("Windseal Sync Settings")
    return {
        "status": "ok" if db_ok else "degraded",
        "version": __version__,
        "database": "ok" if db_ok else "error",
        "sync": {
            "enabled": bool(settings.sync_enabled),
            "phase": settings.sync_phase,
            "tally_agent_status": settings.tally_agent_status,
            "last_heartbeat_at": settings.last_heartbeat_at,
            "last_alter_id": int(settings.last_alter_id or 0),
            "last_reconcile_status": settings.last_reconcile_status,
        },
    }
