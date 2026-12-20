"""Scheduled background tasks executed by Frappe RQ worker."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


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
