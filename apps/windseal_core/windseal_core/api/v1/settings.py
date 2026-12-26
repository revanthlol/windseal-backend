"""Organization, branch profile, notification policy, and automation trigger endpoints."""

from __future__ import annotations

import json
from typing import Any

import frappe

from windseal_core.reporting import get_live_branches
from windseal_core.utils.auth import ADMIN_ROLES, READ_ROLES, require_roles
from windseal_core.utils.gateway import mutate


@frappe.whitelist(methods=["GET"])
def get_settings() -> dict[str, Any]:
    """Return organization defaults, notification toggles, ownership rules, and branches."""
    require_roles(READ_ROLES)
    s = frappe.get_single("Windseal Sync Settings")
    return {
        "organization": {
            "name": getattr(s, "org_display_name", None) or "Windseal Hardware Industries",
            "currency": getattr(s, "default_currency", None) or "INR",
            "timezone": getattr(s, "timezone", None) or "Asia/Kolkata",
        },
        "notifications": {
            "email_alerts_enabled": bool(getattr(s, "email_alerts_enabled", True)),
            "low_stock_alerts_enabled": bool(getattr(s, "low_stock_alerts_enabled", True)),
            "overdue_alerts_enabled": bool(getattr(s, "overdue_alerts_enabled", True)),
            "weekly_digest_enabled": bool(getattr(s, "weekly_digest_enabled", False)),
            "low_stock_threshold": int(getattr(s, "low_stock_threshold", 10) or 10),
            "alert_recipient_emails": getattr(s, "alert_recipient_emails", "") or "",
        },
        "sync": {
            "sync_enabled": bool(s.sync_enabled),
            "sync_phase": s.sync_phase,
            "tally_company_name": s.tally_company_name or "",
            "tally_agent_status": s.tally_agent_status or "Unknown",
        },
        "ownership_rules": {
            r.entity_type: (r.owner_system or "ERPNext")
            for r in (s.get("ownership_rules") or [])
        },
        "branches": get_live_branches(),
    }


@frappe.whitelist(methods=["POST"])
def update_settings(
    org_display_name: str | None = None,
    default_currency: str | None = None,
    timezone: str | None = None,
    email_alerts_enabled: int | bool | None = None,
    low_stock_alerts_enabled: int | bool | None = None,
    overdue_alerts_enabled: int | bool | None = None,
    weekly_digest_enabled: int | bool | None = None,
    low_stock_threshold: int | None = None,
    alert_recipient_emails: str | None = None,
    branch_name: str | None = None,
    branch_manager: str | None = None,
    branch_phone: str | None = None,
    branch_address: str | None = None,
    ownership_updates: str | dict[str, str] | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Update organization defaults, notification toggles, branch profile, or ownership."""
    parsed_ownership = (
        json.loads(ownership_updates)
        if isinstance(ownership_updates, str) and ownership_updates.strip()
        else (ownership_updates if isinstance(ownership_updates, dict) else {})
    )
    payload_snapshot = {
        "org_display_name": org_display_name,
        "default_currency": default_currency,
        "timezone": timezone,
        "email_alerts_enabled": email_alerts_enabled,
        "low_stock_alerts_enabled": low_stock_alerts_enabled,
        "overdue_alerts_enabled": overdue_alerts_enabled,
        "weekly_digest_enabled": weekly_digest_enabled,
        "low_stock_threshold": low_stock_threshold,
        "alert_recipient_emails": alert_recipient_emails,
        "branch_name": branch_name,
        "branch_manager": branch_manager,
        "branch_phone": branch_phone,
        "branch_address": branch_address,
        "ownership_updates": parsed_ownership,
    }

    def _run() -> dict[str, Any]:
        from frappe.utils import now_datetime

        s = frappe.get_single("Windseal Sync Settings")
        if org_display_name is not None:
            s.org_display_name = org_display_name.strip() or "Windseal Hardware Industries"
        if default_currency in ("INR", "USD"):
            s.default_currency = default_currency
        if timezone in ("Asia/Kolkata", "UTC"):
            s.timezone = timezone

        for attr, val in (
            ("email_alerts_enabled", email_alerts_enabled),
            ("low_stock_alerts_enabled", low_stock_alerts_enabled),
            ("overdue_alerts_enabled", overdue_alerts_enabled),
            ("weekly_digest_enabled", weekly_digest_enabled),
        ):
            if val is not None:
                setattr(s, attr, 1 if int(bool(val)) else 0)

        if low_stock_threshold is not None:
            s.low_stock_threshold = max(1, int(low_stock_threshold))
        if alert_recipient_emails is not None:
            s.alert_recipient_emails = alert_recipient_emails.strip()

        for entity_type, owner in parsed_ownership.items():
            if owner not in ("Tally", "ERPNext"):
                frappe.throw(f"Invalid owner_system '{owner}' for {entity_type}.", frappe.ValidationError)
            for row in s.get("ownership_rules") or []:
                if row.entity_type == entity_type:
                    row.owner_system = owner
                    row.cutover_at = now_datetime()
                    break
            else:
                s.append(
                    "ownership_rules",
                    {"entity_type": entity_type, "owner_system": owner, "cutover_at": now_datetime()},
                )

        s.save(ignore_permissions=True)

        if branch_name and frappe.db.exists("Warehouse", branch_name):
            wh = frappe.get_doc("Warehouse", branch_name)
            if branch_manager is not None:
                wh.ws_branch_manager = branch_manager.strip()
            if branch_phone is not None:
                wh.ws_branch_phone = branch_phone.strip()
            if branch_address is not None:
                wh.ws_branch_address = branch_address.strip()
            wh.save(ignore_permissions=True)

        return get_settings()

    return mutate(
        roles=ADMIN_ROLES,
        endpoint="windseal_core.api.v1.settings.update_settings",
        payload=payload_snapshot,
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def trigger_automation(kind: str, idempotency_key: str | None = None) -> dict[str, Any]:
    """Manually trigger one of the scheduled n8n automations (`low_stock`, `overdue`, `weekly_digest`)."""
    if kind not in ("low_stock", "overdue", "weekly_digest"):
        frappe.throw("kind must be low_stock, overdue, or weekly_digest.", frappe.ValidationError)

    def _run() -> dict[str, Any]:
        from windseal_core.utils import tasks

        fn = {
            "low_stock": tasks.send_low_stock_alerts,
            "overdue": tasks.send_overdue_invoice_reminders,
            "weekly_digest": tasks.send_weekly_digest,
        }[kind]
        dispatched = bool(fn())
        return {"kind": kind, "dispatched": dispatched}

    return mutate(
        roles=ADMIN_ROLES,
        endpoint="windseal_core.api.v1.settings.trigger_automation",
        payload={"kind": kind},
        handler=_run,
        idempotency_key=idempotency_key,
    )
