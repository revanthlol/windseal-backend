"""Frappe doc_events hooks for ownership enforcement and n8n webhook dispatch."""

from __future__ import annotations

from typing import Any

from windseal_core.utils.automations import dispatch_automation, http_post_webhook
from windseal_core.utils.ownership import assert_write_allowed


def enforce_document_ownership(doc: Any, method: str | None = None) -> None:
    """Prevent ERP writes to Tally-owned entities and vice versa."""
    if getattr(doc.flags, "ignore_windseal_ownership", False):
        return
    is_from_adapter = bool(getattr(doc.flags, "from_tally_adapter", False))
    assert_write_allowed(doc.doctype, is_from_adapter=is_from_adapter)


def _dispatch_from_settings(
    path_field: str,
    payload: dict[str, Any],
    *,
    policy_flag: str | None = None,
    default_path: str = "",
) -> bool:
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return False
    settings = frappe.get_single("Windseal Sync Settings")
    path = (getattr(settings, path_field, "") or default_path).strip()
    return dispatch_automation(
        settings,
        path=path,
        payload=payload,
        policy_flag=policy_flag,
        async_enqueue=True,
    )


def emit_n8n_event(doc: Any, method: str | None = None) -> None:
    """Enqueue a lightweight domain event webhook to internal n8n (non-blocking)."""
    if getattr(doc.flags, "from_tally_adapter", False):
        return
    _dispatch_from_settings(
        "n8n_event_webhook_path",
        {
            "event": f"{doc.doctype}.{method or 'changed'}",
            "doctype": doc.doctype,
            "name": doc.name,
            "modified": str(getattr(doc, "modified", "")),
        },
        default_path="/webhook/windseal-event",
    )


def emit_n8n_alert(event: str, message: str, details: dict[str, Any] | None = None) -> None:
    """Enqueue an operational alert webhook to internal n8n (`/webhook/windseal-alert`)."""
    _dispatch_from_settings(
        "n8n_alert_webhook_path",
        {
            "event": event,
            "audience": "internal_staff",
            "message": message,
            "details": details or {},
        },
        default_path="/webhook/windseal-alert",
    )


def post_webhook(url: str, payload: dict[str, Any], timeout: int = 5) -> None:
    """Deliver a JSON webhook payload to internal n8n; log errors without crashing jobs."""
    http_post_webhook(url, payload, timeout=timeout)
