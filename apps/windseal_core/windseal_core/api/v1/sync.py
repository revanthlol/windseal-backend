"""Sync dashboard, ownership control, mapping config, and reconciliation endpoints."""

from __future__ import annotations

import json
from typing import Any

import frappe

from windseal_core.utils.auth import ACCOUNTS_ROLES, ADMIN_ROLES, READ_ROLES, require_roles
from windseal_core.utils.gateway import fetch_doc, mutate, query_page


@frappe.whitelist(methods=["GET"])
def dashboard() -> dict[str, Any]:
    require_roles(READ_ROLES)
    settings = frappe.get_single("Windseal Sync Settings")
    return {
        "sync_enabled": bool(settings.sync_enabled),
        "sync_phase": settings.sync_phase,
        "write_back_enabled": bool(settings.write_back_enabled),
        "tally_company_name": settings.tally_company_name,
        "tally_agent_status": settings.tally_agent_status,
        "last_heartbeat_at": settings.last_heartbeat_at,
        "last_alter_id": int(settings.last_alter_id or 0),
        "last_reconcile_at": settings.last_reconcile_at,
        "last_reconcile_status": settings.last_reconcile_status,
        "failed_log_count": frappe.db.count("Windseal Sync Log", {"status": "Failed"}),
        "pending_outbox_count": frappe.db.count(
            "Windseal Tally Outbox", {"status": ["in", ["Pending", "Dispatched"]]}
        ),
        "ownership_rules": [
            {
                "entity_type": r.entity_type,
                "owner_system": r.owner_system,
                "cutover_at": r.cutover_at,
                "notes": r.notes,
            }
            for r in (settings.get("ownership_rules") or [])
        ],
        "recent_batches": frappe.get_all(
            "Windseal Sync Batch",
            fields=[
                "name", "source", "entity_type", "status", "from_alter_id",
                "to_alter_id", "total_records", "created_count", "updated_count",
                "failed_count", "completed_at",
            ],
            order_by="creation desc",
            limit_page_length=10,
        ),
    }


@frappe.whitelist(methods=["POST"])
def set_entity_ownership(
    entity_type: str,
    owner_system: str,
    notes: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if owner_system not in ("Tally", "ERPNext"):
        frappe.throw("owner_system must be 'Tally' or 'ERPNext'.", frappe.ValidationError)

    def _run() -> dict[str, Any]:
        from frappe.utils import now_datetime

        settings = frappe.get_single("Windseal Sync Settings")
        for row in settings.get("ownership_rules") or []:
            if row.entity_type == entity_type:
                row.owner_system = owner_system
                row.cutover_at = now_datetime()
                if notes:
                    row.notes = notes
                break
        else:
            settings.append(
                "ownership_rules",
                {
                    "entity_type": entity_type,
                    "owner_system": owner_system,
                    "cutover_at": now_datetime(),
                    "notes": notes,
                },
            )
        settings.save(ignore_permissions=True)
        return {"entity_type": entity_type, "owner_system": owner_system}

    return mutate(
        roles=ADMIN_ROLES,
        endpoint="windseal_core.api.v1.sync.set_entity_ownership",
        payload={"entity_type": entity_type, "owner_system": owner_system, "notes": notes},
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_sync_batches(page: int = 1, page_size: int = 25, status: str | None = None) -> dict[str, Any]:
    return query_page(
        "Windseal Sync Batch",
        roles=READ_ROLES,
        fields=(
            "name", "source", "tally_company", "entity_type", "status",
            "from_alter_id", "to_alter_id", "total_records", "created_count",
            "updated_count", "skipped_count", "deleted_count", "failed_count",
            "started_at", "completed_at",
        ),
        page=page,
        page_size=page_size,
        filters={"status": status} if status else {},
        order_by="creation desc",
    )


@frappe.whitelist(methods=["GET"])
def list_sync_logs(
    page: int = 1,
    page_size: int = 25,
    batch: str | None = None,
    status: str | None = None,
    tally_guid: str | None = None,
) -> dict[str, Any]:
    filters = {k: v for k, v in (("batch", batch), ("status", status), ("tally_guid", tally_guid)) if v}
    return query_page(
        "Windseal Sync Log",
        roles=READ_ROLES,
        fields=(
            "name", "batch", "entity_type", "tally_guid", "tally_alter_id",
            "action", "status", "erp_doctype", "erp_name", "error_message", "creation",
        ),
        page=page,
        page_size=page_size,
        filters=filters,
        order_by="creation desc",
    )


@frappe.whitelist(methods=["GET"])
def list_mappings(page: int = 1, page_size: int = 50, mapping_type: str | None = None) -> dict[str, Any]:
    return query_page(
        "Windseal Tally Mapping",
        roles=READ_ROLES,
        fields=(
            "name", "mapping_type", "direction", "is_active", "tally_company",
            "tally_name", "erp_doctype", "erp_name", "transform_config_json", "notes",
        ),
        page=page,
        page_size=page_size,
        filters={"mapping_type": mapping_type} if mapping_type else {},
        order_by="mapping_type asc, tally_name asc",
    )


@frappe.whitelist(methods=["POST"])
def upsert_mapping(
    mapping_type: str,
    tally_name: str,
    erp_doctype: str,
    erp_name: str,
    direction: str = "Tally to ERPNext",
    tally_company: str = "*",
    transform_config: dict[str, Any] | str | None = None,
    is_active: int = 1,
    notes: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    cfg_str = json.dumps(transform_config) if isinstance(transform_config, dict) else (transform_config or "")
    payload = {
        "mapping_type": mapping_type,
        "tally_name": tally_name,
        "erp_doctype": erp_doctype,
        "erp_name": erp_name,
        "direction": direction,
        "tally_company": tally_company or "*",
        "transform_config_json": cfg_str,
        "is_active": int(bool(is_active)),
        "notes": notes,
    }

    def _run() -> dict[str, Any]:
        existing = frappe.db.get_value(
            "Windseal Tally Mapping",
            {"mapping_type": mapping_type, "tally_name": tally_name, "tally_company": tally_company or "*"},
            "name",
        )
        if existing:
            doc = frappe.get_doc("Windseal Tally Mapping", existing)
            doc.update(payload)
            doc.save(ignore_permissions=True)
            return {"name": doc.name, "action": "updated"}
        doc = frappe.get_doc({"doctype": "Windseal Tally Mapping", **payload})
        doc.insert(ignore_permissions=True)
        return {"name": doc.name, "action": "created"}

    return mutate(
        roles=ACCOUNTS_ROLES,
        endpoint="windseal_core.api.v1.sync.upsert_mapping",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_reconcile_reports(page: int = 1, page_size: int = 25) -> dict[str, Any]:
    return query_page(
        "Windseal Reconcile Report",
        roles=READ_ROLES,
        fields=(
            "name", "report_date", "company", "period_from", "period_to",
            "overall_status", "total_variance", "drift_line_count",
            "accountant_signoff", "signed_off_by", "signed_off_at",
        ),
        page=page,
        page_size=page_size,
        order_by="creation desc",
    )


@frappe.whitelist(methods=["GET"])
def get_reconcile_report(report_name: str) -> dict[str, Any]:
    return fetch_doc("Windseal Reconcile Report", report_name, roles=READ_ROLES)


@frappe.whitelist(methods=["POST"])
def retry_sync_log(log_name: str, idempotency_key: str | None = None) -> dict[str, Any]:
    from windseal_core.adapters.tally.service import retry_failed_sync_log

    return mutate(
        roles=ACCOUNTS_ROLES,
        endpoint="windseal_core.api.v1.sync.retry_sync_log",
        payload={"log_name": log_name},
        handler=lambda: retry_failed_sync_log(log_name),
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def signoff_reconcile_report(
    report_name: str,
    notes: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    def _run() -> dict[str, Any]:
        doc = frappe.get_doc("Windseal Reconcile Report", report_name)
        doc.accountant_signoff = 1
        if notes:
            doc.notes = notes
        doc.save(ignore_permissions=True)
        return {
            "name": doc.name,
            "overall_status": doc.overall_status,
            "signed_off_by": doc.signed_off_by,
            "signed_off_at": doc.signed_off_at,
        }

    return mutate(
        roles=ACCOUNTS_ROLES,
        endpoint="windseal_core.api.v1.sync.signoff_reconcile_report",
        payload={"report_name": report_name, "notes": notes},
        handler=_run,
        idempotency_key=idempotency_key,
    )
