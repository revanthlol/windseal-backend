"""Frappe doc_events hooks for ownership enforcement and n8n webhook dispatch."""

from __future__ import annotations

import json
import urllib.request
from typing import Any

from windseal_core.utils.ownership import assert_write_allowed


def enforce_document_ownership(doc: Any, method: str | None = None) -> None:
    """Prevent ERP writes to Tally-owned entities and vice versa."""
    if getattr(doc.flags, "ignore_windseal_ownership", False):
        return
    is_from_adapter = bool(getattr(doc.flags, "from_tally_adapter", False))
    assert_write_allowed(doc.doctype, is_from_adapter=is_from_adapter)


def _enqueue_n8n(path_field: str, payload: dict[str, Any]) -> None:
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return
    settings = frappe.get_single("Windseal Sync Settings")
    base_url = (settings.n8n_base_url or "").rstrip("/")
    path = (getattr(settings, path_field, "") or "").strip()
    if not base_url or not path:
        return
    if not path.startswith("/"):
        path = f"/{path}"

    frappe.enqueue(
        "windseal_core.utils.hooks.post_webhook",
        queue="short",
        url=f"{base_url}{path}",
        payload=payload,
        enqueue_after_commit=True,
    )


def emit_n8n_event(doc: Any, method: str | None = None) -> None:
    """Enqueue a lightweight domain event webhook to internal n8n (non-blocking)."""
    if getattr(doc.flags, "from_tally_adapter", False):
        return
    _enqueue_n8n(
        "n8n_event_webhook_path",
        {
            "event": f"{doc.doctype}.{method or 'changed'}",
            "doctype": doc.doctype,
            "name": doc.name,
            "modified": str(getattr(doc, "modified", "")),
        },
    )


def emit_n8n_alert(event: str, message: str, details: dict[str, Any] | None = None) -> None:
    """Enqueue an operational alert webhook to internal n8n (`/webhook/windseal-alert`)."""
    _enqueue_n8n(
        "n8n_alert_webhook_path",
        {
            "event": event,
            "message": message,
            "details": details or {},
        },
    )


def post_webhook(url: str, payload: dict[str, Any], timeout: int = 5) -> None:
    """Deliver a JSON webhook payload to internal n8n; log errors without crashing jobs."""
    data = json.dumps(payload, default=str).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout):
            pass
    except Exception as exc:
        try:
            import frappe

            frappe.log_error(title="Windseal n8n webhook failed", message=f"{url}: {exc}")
        except Exception:
            pass
