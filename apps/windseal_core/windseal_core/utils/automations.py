"""Deep automation policy & alert dispatcher module behind an injectable n8n adapter seam."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from datetime import date
from typing import Any

WebhookTransport = Callable[[str, dict[str, Any]], None]


def parse_recipient_emails(raw: str | None) -> list[str]:
    """Split comma/newline-separated internal alert recipient emails cleanly."""
    if not raw:
        return []
    parts = [p.strip() for chunk in str(raw).replace("\n", ",").split(",") for p in [chunk] if chunk.strip()]
    return [p for p in parts if "@" in p]


def http_post_webhook(url: str, payload: dict[str, Any], timeout: int = 5) -> None:
    """Default production HTTP adapter delivering JSON payloads to internal n8n."""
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


def build_low_stock_alert_payload(
    bins: list[dict[str, Any]],
    *,
    threshold: float = 10.0,
) -> dict[str, Any] | None:
    """Build a structured internal low-stock alert payload, or None when stock is healthy."""
    low_items = [
        {
            "item_code": row.get("item_code"),
            "item_name": row.get("item_name") or row.get("item_code"),
            "warehouse": row.get("warehouse"),
            "actual_qty": float(row.get("actual_qty") or 0.0),
            "threshold": float(threshold),
        }
        for row in bins
        if float(row.get("actual_qty") or 0.0) <= float(threshold)
    ]
    if not low_items:
        return None
    return {
        "event": "inventory.low_stock",
        "audience": "internal_staff",
        "message": f"{len(low_items)} branch SKU bin(s) at or below reorder threshold ({int(threshold)}).",
        "details": {
            "count": len(low_items),
            "threshold": float(threshold),
            "items": low_items[:25],
        },
    }


def build_overdue_invoice_payload(
    invoices: list[dict[str, Any]],
    *,
    as_of: str | None = None,
) -> dict[str, Any] | None:
    """Build an internal-only overdue invoice reminder payload for Accounts & Sales staff.

    Never addresses external customers directly; includes customer contact info for follow-up.
    """
    ref_date = date.fromisoformat(as_of) if as_of else date.today()
    overdue: list[dict[str, Any]] = []
    total_overdue = 0.0
    for inv in invoices:
        outstanding = float(inv.get("outstanding_amount") or 0.0)
        due_str = str(inv.get("due_date") or "")[:10]
        if outstanding <= 0 or not due_str:
            continue
        try:
            due = date.fromisoformat(due_str)
        except ValueError:
            continue
        days_overdue = (ref_date - due).days
        if days_overdue <= 0:
            continue
        total_overdue += outstanding
        overdue.append(
            {
                "invoice": inv.get("name"),
                "customer": inv.get("customer"),
                "branch": inv.get("ws_dispatch_branch") or "",
                "due_date": due_str,
                "days_overdue": days_overdue,
                "outstanding_amount": round(outstanding, 2),
                "contact_phone": inv.get("mobile_no") or "",
                "contact_email": inv.get("email_id") or "",
            }
        )
    if not overdue:
        return None
    overdue.sort(key=lambda r: r["days_overdue"], reverse=True)
    return {
        "event": "accounts.overdue_invoices",
        "audience": "internal_staff",
        "message": (
            f"{len(overdue)} overdue Sales Invoice(s) totaling ₹{round(total_overdue, 2):,.2f} "
            "require internal Accounts/Sales follow-up."
        ),
        "details": {
            "as_of": ref_date.isoformat(),
            "count": len(overdue),
            "total_overdue": round(total_overdue, 2),
            "invoices": overdue[:25],
        },
    }


def build_weekly_digest_payload(metrics: dict[str, Any]) -> dict[str, Any]:
    """Build weekly executive summary payload for n8n email/Telegram/Slack delivery."""
    return {
        "event": "executive.weekly_digest",
        "audience": "internal_staff",
        "message": (
            f"Weekly Digest: Revenue ₹{float(metrics.get('revenue_total') or 0):,.2f}, "
            f"Receivables ₹{float(metrics.get('receivables_outstanding') or 0):,.2f}, "
            f"Open Leads {int(metrics.get('open_leads') or 0)}, "
            f"Low-Stock Bins {int(metrics.get('low_stock_bins') or 0)}."
        ),
        "details": metrics,
    }


def dispatch_automation(
    settings: Any,
    *,
    path: str,
    payload: dict[str, Any],
    policy_flag: str | None = None,
    transport: WebhookTransport | None = None,
    async_enqueue: bool = True,
) -> bool:
    """Apply policy toggles, attach internal email metadata, and deliver across the n8n seam."""
    if policy_flag and not bool(getattr(settings, policy_flag, True)):
        return False

    base_url = (getattr(settings, "n8n_base_url", None) or "").rstrip("/")
    clean_path = (path or "").strip()
    if not base_url or not clean_path:
        return False
    if not clean_path.startswith("/"):
        clean_path = f"/{clean_path}"

    enriched = {
        **payload,
        "email_enabled": bool(getattr(settings, "email_alerts_enabled", True)),
        "recipients": parse_recipient_emails(getattr(settings, "alert_recipient_emails", "")),
        "organization": getattr(settings, "org_display_name", None) or "Windseal Hardware Industries",
    }
    url = f"{base_url}{clean_path}"

    if transport is not None:
        transport(url, enriched)
        return True

    if async_enqueue:
        import frappe

        frappe.enqueue(
            "windseal_core.utils.hooks.post_webhook",
            queue="short",
            url=url,
            payload=enriched,
            enqueue_after_commit=True,
        )
        return True

    http_post_webhook(url, enriched)
    return True
