"""Scheduled background tasks executed by Frappe RQ worker."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from windseal_core.utils.automations import (
    WebhookTransport,
    build_low_stock_alert_payload,
    build_overdue_invoice_payload,
    build_weekly_digest_payload,
    dispatch_automation,
)


def check_tally_heartbeat() -> None:
    """Mark Tally agent offline if no heartbeat arrived within 2 minutes."""
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return
    settings = frappe.get_single("Windseal Sync Settings")
    if settings.sync_phase == "Archive" or not settings.last_heartbeat_at:
        return

    last_hb = settings.last_heartbeat_at
    if isinstance(last_hb, str):
        last_hb = datetime.fromisoformat(last_hb)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if (now - last_hb) > timedelta(minutes=2) and settings.tally_agent_status == "Online":
        settings.tally_agent_status = "Agent Offline"
        settings.save(ignore_permissions=True)
        from windseal_core.utils.hooks import emit_n8n_alert

        emit_n8n_alert(
            event="tally.agent_offline",
            message="No heartbeat from Windseal Tally agent for over 2 minutes.",
            details={"last_heartbeat_at": str(settings.last_heartbeat_at)},
        )


def send_low_stock_alerts(transport: WebhookTransport | None = None) -> bool:
    """Daily job: emit internal low-stock alert when enabled and bins fall below threshold."""
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return False
    settings = frappe.get_single("Windseal Sync Settings")
    if not bool(getattr(settings, "low_stock_alerts_enabled", True)):
        return False

    threshold = float(getattr(settings, "low_stock_threshold", 10) or 10)
    rows = frappe.db.sql(
        """
        SELECT b.item_code, i.item_name, b.warehouse, b.actual_qty
        FROM `tabBin` b
        LEFT JOIN `tabItem` i ON i.name = b.item_code
        WHERE b.actual_qty <= %s
        ORDER BY b.actual_qty ASC
        LIMIT 50
        """,
        (threshold,),
        as_dict=True,
    )
    payload = build_low_stock_alert_payload(rows or [], threshold=threshold)
    if not payload:
        return False
    return dispatch_automation(
        settings,
        path="/webhook/windseal-low-stock",
        payload=payload,
        policy_flag="low_stock_alerts_enabled",
        transport=transport,
        async_enqueue=transport is None,
    )


def send_overdue_invoice_reminders(
    *,
    as_of: str | None = None,
    transport: WebhookTransport | None = None,
) -> bool:
    """Daily job: emit internal Accounts/Sales reminders for overdue Sales Invoices."""
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return False
    settings = frappe.get_single("Windseal Sync Settings")
    if not bool(getattr(settings, "overdue_alerts_enabled", True)):
        return False

    rows = frappe.db.sql(
        """
        SELECT si.name, si.customer, si.ws_dispatch_branch, si.due_date,
               si.outstanding_amount, c.mobile_no, c.email_id
        FROM `tabSales Invoice` si
        LEFT JOIN `tabCustomer` c ON c.name = si.customer
        WHERE si.docstatus = 1
          AND si.tally_soft_deleted = 0
          AND si.outstanding_amount > 0
        ORDER BY si.due_date ASC
        LIMIT 100
        """,
        as_dict=True,
    )
    payload = build_overdue_invoice_payload(rows or [], as_of=as_of)
    if not payload:
        return False
    return dispatch_automation(
        settings,
        path="/webhook/windseal-overdue-reminder",
        payload=payload,
        policy_flag="overdue_alerts_enabled",
        transport=transport,
        async_enqueue=transport is None,
    )


def send_weekly_digest(transport: WebhookTransport | None = None) -> bool:
    """Weekly job: compile and dispatch executive KPI digest when enabled."""
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return False
    settings = frappe.get_single("Windseal Sync Settings")
    if not bool(getattr(settings, "weekly_digest_enabled", False)):
        return False

    from windseal_core.reporting import compute_business_overview

    metrics = compute_business_overview()
    payload = build_weekly_digest_payload(metrics)
    return dispatch_automation(
        settings,
        path="/webhook/windseal-weekly-digest",
        payload=payload,
        policy_flag="weekly_digest_enabled",
        transport=transport,
        async_enqueue=transport is None,
    )


def prune_idempotency_records() -> None:
    """Delete expired idempotency records so MariaDB stays lean."""
    import frappe

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    frappe.db.delete("Windseal Idempotency Record", {"expires_at": ["<", now]})


def prune_old_sync_logs() -> None:
    """Delete sync logs older than configured retention days."""
    import frappe

    settings = frappe.get_single("Windseal Sync Settings")
    days = int(settings.sync_log_retention_days or 90)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).replace(tzinfo=None)
    frappe.db.delete("Windseal Sync Log", {"creation": ["<", cutoff]})
