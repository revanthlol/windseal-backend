"""Idempotency key validation and storage backed by Windseal Idempotency Record."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Callable


def compute_request_hash(payload: Any) -> str:
    """Return deterministic SHA-256 hex digest of a JSON-serializable payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def extract_idempotency_key(explicit_key: str | None = None) -> str | None:
    """Read idempotency key from explicit argument or `Idempotency-Key` header."""
    if explicit_key and str(explicit_key).strip():
        return str(explicit_key).strip()[:128]
    try:
        import frappe

        req = getattr(frappe.local, "request", None)
        if req and getattr(req, "headers", None):
            header_val = req.headers.get("Idempotency-Key") or req.headers.get("X-Idempotency-Key")
            if header_val and header_val.strip():
                return header_val.strip()[:128]
    except Exception:
        return None
    return None


def execute_idempotent(
    *,
    endpoint: str,
    payload: Any,
    handler: Callable[[], dict[str, Any]],
    idempotency_key: str | None = None,
    method: str = "POST",
    require_key: bool = True,
    ttl_hours: int = 72,
) -> dict[str, Any]:
    """Run `handler()` once per idempotency key; replay stored response on retries."""
    import frappe

    key = extract_idempotency_key(idempotency_key)
    if not key:
        if require_key:
            frappe.throw(
                "Missing required Idempotency-Key header or idempotency_key parameter.",
                frappe.ValidationError,
            )
        return handler()

    req_hash = compute_request_hash(payload)
    if frappe.db.exists("Windseal Idempotency Record", key):
        existing = frappe.db.get_value(
            "Windseal Idempotency Record",
            key,
            ["endpoint", "request_hash", "response_json"],
            as_dict=True,
        )
        if existing.request_hash != req_hash or existing.endpoint != endpoint:
            frappe.throw(
                "Idempotency-Key already used with a different request payload or endpoint.",
                frappe.ValidationError,
            )
        cached = json.loads(existing.response_json or "{}")
        cached["_idempotent_replay"] = True
        return cached

    result = handler()
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=ttl_hours)).replace(tzinfo=None)
    doc = frappe.get_doc(
        {
            "doctype": "Windseal Idempotency Record",
            "idempotency_key": key,
            "endpoint": endpoint,
            "method": method,
            "request_hash": req_hash,
            "status_code": 200,
            "expires_at": expires_at,
            "response_json": json.dumps(result, default=str),
        }
    )
    doc.insert(ignore_permissions=True)
    return result
