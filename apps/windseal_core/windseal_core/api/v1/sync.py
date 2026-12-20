"""Sync dashboard, ownership control, mapping config, and reconciliation endpoints."""

from __future__ import annotations

import json
from typing import Any

import frappe

from windseal_core.utils.auth import ACCOUNTS_ROLES, ADMIN_ROLES, READ_ROLES, require_roles
from windseal_core.utils.idempotency import execute_idempotent
from windseal_core.utils.pagination import paginated_envelope, parse_pagination


@frappe.whitelist(methods=["GET"])
def dashboard() -> dict[str, Any]:
    """Return high-level sync dashboard metrics for the frontend UI."""
    require_roles(READ_ROLES)
    settings = frappe.get_single("Windseal Sync Settings")

    failed_logs = frappe.db.count("Windseal Sync Log", {"status": "Failed"})
    pending_outbox = frappe.db.count("Windseal Tally Outbox", {"status": ["in", ["Pending", "Dispatched"]]})
    last_batches = frappe.get_all(
        "Windseal Sync Batch",
        fields=[
            "name",
            "source",
            "entity_type",
            "status",
            "from_alter_id",
            "to_alter_id",
            "total_records",
            "created_count",
            "updated_count",
            "failed_count",
            "completed_at",
        ],
        order_by="creation desc",
        limit_page_length=10,
    )
    ownership = [
        {
            "entity_type": r.entity_type,
            "owner_system": r.owner_system,
            "cutover_at": r.cutover_at,
            "notes": r.notes,
        }
        for r in (settings.get("ownership_rules") or [])
    ]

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
        "failed_log_count": failed_logs,
        "pending_outbox_count": pending_outbox,
        "ownership_rules": ownership,
        "recent_batches": last_batches,
    }


@frappe.whitelist(methods=["POST"])
def set_entity_ownership(
    entity_type: str,
    owner_system: str,
    notes: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Flip ownership of one entity type between `Tally` and `ERPNext` (Admin only)."""
    require_roles(ADMIN_ROLES)
    if owner_system not in ("Tally", "ERPNext"):
        frappe.throw("owner_system must be 'Tally' or 'ERPNext'.")

    payload = {"entity_type": entity_type, "owner_system": owner_system, "notes": notes}

    def _run() -> dict[str, Any]:
        from frappe.utils import now_datetime

        settings = frappe.get_single("Windseal Sync Settings")
        updated = False
        for row in settings.get("ownership_rules") or []:
            if row.entity_type == entity_type:
                row.owner_system = owner_system
                row.cutover_at = now_datetime()
                if notes:
                    row.notes = notes
                updated = True
                break
        if not updated:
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

    return execute_idempotent(
        endpoint="windseal_core.api.v1.sync.set_entity_ownership",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_sync_batches(
    page: int = 1,
    page_size: int = 25,
    status: str | None = None,
) -> dict[str, Any]:
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters = {"status": status} if status else {}
    total = frappe.db.count("Windseal Sync Batch", filters)
    rows = frappe.get_all(
        "Windseal Sync Batch",
        filters=filters,
        fields=[
            "name",
            "source",
            "tally_company",
            "entity_type",
            "status",
            "from_alter_id",
            "to_alter_id",
            "total_records",
            "created_count",
            "updated_count",
            "skipped_count",
            "deleted_count",
            "failed_count",
            "started_at",
            "completed_at",
        ],
        order_by="creation desc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


@frappe.whitelist(methods=["GET"])
def list_sync_logs(
    page: int = 1,
    page_size: int = 25,
    batch: str | None = None,
    status: str | None = None,
    tally_guid: str | None = None,
) -> dict[str, Any]:
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters: dict[str, Any] = {}
    if batch:
        filters["batch"] = batch
    if status:
        filters["status"] = status
    if tally_guid:
        filters["tally_guid"] = tally_guid
    total = frappe.db.count("Windseal Sync Log", filters)
    rows = frappe.get_all(
        "Windseal Sync Log",
        filters=filters,
        fields=[
            "name",
            "batch",
            "entity_type",
            "tally_guid",
            "tally_alter_id",
            "action",
            "status",
            "erp_doctype",
            "erp_name",
            "error_message",
            "creation",
        ],
        order_by="creation desc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


@frappe.whitelist(methods=["GET"])
def list_mappings(
    page: int = 1,
    page_size: int = 50,
    mapping_type: str | None = None,
) -> dict[str, Any]:
    """List pluggable Tally -> ERPNext mapping rules."""
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    filters = {"mapping_type": mapping_type} if mapping_type else {}
    total = frappe.db.count("Windseal Tally Mapping", filters)
    rows = frappe.get_all(
        "Windseal Tally Mapping",
        filters=filters,
        fields=[
            "name",
            "mapping_type",
            "direction",
            "is_active",
            "tally_company",
            "tally_name",
            "erp_doctype",
            "erp_name",
            "transform_config_json",
            "notes",
        ],
        order_by="mapping_type asc, tally_name asc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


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
    """Create or update a Tally mapping rule without redeploying code."""
    require_roles(ACCOUNTS_ROLES)
    cfg_str = (
        json.dumps(transform_config)
        if isinstance(transform_config, dict)
        else (transform_config or "")
    )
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
            {
                "mapping_type": mapping_type,
                "tally_name": tally_name,
                "tally_company": tally_company or "*",
            },
            "name",
        )
        if existing:
            doc = frappe.get_doc("Windseal Tally Mapping", existing)
            doc.update(payload)
            doc.save(ignore_permissions=True)
            action = "updated"
        else:
            doc = frappe.get_doc({"doctype": "Windseal Tally Mapping", **payload})
            doc.insert(ignore_permissions=True)
            action = "created"
        return {"name": doc.name, "action": action}

    return execute_idempotent(
        endpoint="windseal_core.api.v1.sync.upsert_mapping",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def list_reconcile_reports(page: int = 1, page_size: int = 25) -> dict[str, Any]:
    require_roles(READ_ROLES)
    p, ps, offset = parse_pagination(page, page_size)
    total = frappe.db.count("Windseal Reconcile Report")
    rows = frappe.get_all(
        "Windseal Reconcile Report",
        fields=[
            "name",
            "report_date",
            "company",
            "period_from",
            "period_to",
            "overall_status",
            "total_variance",
            "drift_line_count",
            "accountant_signoff",
            "signed_off_by",
            "signed_off_at",
        ],
        order_by="creation desc",
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


@frappe.whitelist(methods=["GET"])
def get_reconcile_report(report_name: str) -> dict[str, Any]:
    """Fetch a reconciliation report along with all line-level variance entries."""
    require_roles(READ_ROLES)
    if not report_name or not frappe.db.exists("Windseal Reconcile Report", report_name):
        frappe.throw(
            f"Windseal Reconcile Report '{report_name}' not found.",
            frappe.DoesNotExistError,
        )
    return frappe.get_doc("Windseal Reconcile Report", report_name).as_dict()


@frappe.whitelist(methods=["POST"])
def retry_sync_log(
    log_name: str,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Replay a failed sync log after fixing its mapping rule (Accounts / Admin)."""
    require_roles(ACCOUNTS_ROLES)
    from windseal_core.adapters.tally.service import retry_failed_sync_log

    return execute_idempotent(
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
    require_roles(ACCOUNTS_ROLES)
    payload = {"report_name": report_name, "notes": notes}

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

    return execute_idempotent(
        endpoint="windseal_core.api.v1.sync.signoff_reconcile_report",
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )
