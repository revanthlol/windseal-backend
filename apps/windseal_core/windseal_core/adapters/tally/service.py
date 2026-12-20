"""Frappe-integrated Tally ingest, soft-delete reconciliation, and batch orchestration."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from windseal_core.adapters.tally.mapper import MappingRule, TallyMapper
from windseal_core.adapters.tally.models import TallyLedger, TallyStockItem, TallyVoucher
from windseal_core.adapters.tally.reconcile import compute_guid_deletions, reconcile_snapshots
from windseal_core.utils.ownership import get_entity_owner, is_write_allowed


def load_mapper(tally_company: str = "*", default_company: str = "") -> TallyMapper:
    """Build a `TallyMapper` from active `Windseal Tally Mapping` records."""
    import frappe

    rules: list[MappingRule] = []
    rows = frappe.get_all(
        "Windseal Tally Mapping",
        filters={
            "is_active": 1,
            "direction": ["in", ["Both", "Tally to ERPNext"]],
            "tally_company": ["in", ["*", tally_company or "*"]],
        },
        fields=[
            "mapping_type",
            "tally_name",
            "erp_doctype",
            "erp_name",
            "tally_company",
            "transform_config_json",
        ],
    )
    for row in rows:
        cfg = json.loads(row.transform_config_json) if row.transform_config_json else {}
        rules.append(
            MappingRule(
                mapping_type=row.mapping_type,
                tally_name=row.tally_name,
                erp_doctype=row.erp_doctype,
                erp_name=row.erp_name,
                tally_company=row.tally_company,
                transform_config=cfg,
            )
        )
    return TallyMapper(rules=rules, default_company=default_company)


def _payload_hash(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_ownership_map() -> dict[str, str]:
    """Read all entity ownership rules once per batch to avoid N+1 settings queries."""
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return {}
    settings = frappe.get_single("Windseal Sync Settings")
    return {r.entity_type: (r.owner_system or "ERPNext") for r in (settings.get("ownership_rules") or [])}


def _upsert_by_guid(
    doctype: str,
    payload: dict[str, Any],
    *,
    batch_name: str,
    owner_map: dict[str, str] | None = None,
    synced_at: Any = None,
    idempotency_key: str | None = None,
) -> tuple[str, str]:
    """Idempotently create or update a synced document keyed on `tally_guid`."""
    import frappe
    from frappe.utils import now_datetime

    owner = owner_map.get(doctype, "ERPNext") if owner_map is not None else get_entity_owner(doctype)
    allowed, reason = is_write_allowed(doctype, owner, is_from_adapter=True)
    if not allowed:
        frappe.get_doc(
            {
                "doctype": "Windseal Sync Log",
                "batch": batch_name,
                "entity_type": doctype,
                "tally_guid": payload.get("tally_guid"),
                "tally_alter_id": payload.get("tally_alter_id", 0),
                "action": "Skip",
                "status": "Blocked",
                "idempotency_key": idempotency_key,
                "error_message": reason,
            }
        ).insert(ignore_permissions=True)
        return "skipped", ""

    guid = payload["tally_guid"]
    payload["tally_last_synced_at"] = synced_at or now_datetime()
    existing_name = frappe.db.get_value(doctype, {"tally_guid": guid}, "name")

    if existing_name:
        doc = frappe.get_doc(doctype, existing_name)
        doc.update(payload)
        doc.flags.from_tally_adapter = True
        doc.save(ignore_permissions=True)
        action = "Update"
        result_key = "updated"
    else:
        doc = frappe.get_doc(payload)
        doc.flags.from_tally_adapter = True
        doc.insert(ignore_permissions=True)
        action = "Create"
        result_key = "created"

    frappe.get_doc(
        {
            "doctype": "Windseal Sync Log",
            "batch": batch_name,
            "entity_type": doctype,
            "tally_guid": guid,
            "tally_alter_id": payload.get("tally_alter_id", 0),
            "action": action,
            "status": "Success",
            "erp_doctype": doctype,
            "erp_name": doc.name,
            "idempotency_key": idempotency_key,
            "payload_hash": _payload_hash(payload),
        }
    ).insert(ignore_permissions=True)
    return result_key, doc.name


def ingest_mapped_records(
    *,
    source: str,
    entity_type: str,
    tally_company: str,
    ledgers: list[TallyLedger] | None = None,
    stock_items: list[TallyStockItem] | None = None,
    vouchers: list[TallyVoucher] | None = None,
    batch_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Process a batch of typed Tally records into ERPNext with full audit logging."""
    import frappe
    from frappe.utils import now_datetime

    default_company = frappe.defaults.get_global_default("company") or tally_company
    mapper = load_mapper(tally_company=tally_company, default_company=default_company)

    items_to_process: list[tuple[str, dict[str, Any]]] = []
    alter_ids: list[int] = []

    for lg in ledgers or []:
        alter_ids.append(lg.alter_id)
        mapped = mapper.map_ledger_to_party(lg)
        if mapped:
            items_to_process.append(mapped)

    for si in stock_items or []:
        alter_ids.append(si.alter_id)
        items_to_process.append(("Item", mapper.map_stock_item(si)))

    for vc in vouchers or []:
        alter_ids.append(vc.alter_id)
        mapped = mapper.map_voucher(vc)
        if mapped:
            items_to_process.append(mapped)

    resolved_batch_id = batch_id or f"WS-SYNC-{frappe.generate_hash(length=10).upper()}"
    batch = frappe.get_doc(
        {
            "doctype": "Windseal Sync Batch",
            "batch_id": resolved_batch_id,
            "source": source,
            "tally_company": tally_company,
            "entity_type": entity_type,
            "status": "Running",
            "from_alter_id": min(alter_ids) if alter_ids else 0,
            "to_alter_id": max(alter_ids) if alter_ids else 0,
            "started_at": now_datetime(),
            "total_records": len(items_to_process),
        }
    )
    batch.insert(ignore_permissions=True)

    counts = {"created": 0, "updated": 0, "skipped": 0, "failed": 0}
    errors: list[str] = []
    owner_map = _load_ownership_map()
    synced_at = now_datetime()

    for idx, (doctype, payload) in enumerate(items_to_process):
        savepoint = f"ws_sync_row_{idx}"
        use_savepoint = hasattr(frappe.db, "savepoint") and hasattr(frappe.db, "rollback")
        if use_savepoint:
            frappe.db.savepoint(savepoint)
        try:
            key, _ = _upsert_by_guid(
                doctype,
                payload,
                batch_name=batch.name,
                owner_map=owner_map,
                synced_at=synced_at,
                idempotency_key=idempotency_key,
            )
            counts[key] += 1
        except Exception as exc:
            if use_savepoint:
                frappe.db.rollback(save_point=savepoint)
            counts["failed"] += 1
            counts["failed"] += 1
            msg = f"{doctype} {payload.get('tally_guid')}: {exc}"
            errors.append(msg)
            frappe.get_doc(
                {
                    "doctype": "Windseal Sync Log",
                    "batch": batch.name,
                    "entity_type": doctype,
                    "tally_guid": payload.get("tally_guid"),
                    "tally_alter_id": payload.get("tally_alter_id", 0),
                    "action": "Error",
                    "status": "Failed",
                    "idempotency_key": idempotency_key,
                    "error_message": str(exc),
                    "raw_payload_json": json.dumps(payload, default=str),
                }
            ).insert(ignore_permissions=True)

    batch.created_count = counts["created"]
    batch.updated_count = counts["updated"]
    batch.skipped_count = counts["skipped"]
    batch.failed_count = counts["failed"]
    batch.completed_at = now_datetime()
    batch.error_summary = "\n".join(errors[:50]) if errors else ""
    if counts["failed"] == 0:
        batch.status = "Completed"
    elif counts["created"] + counts["updated"] > 0:
        batch.status = "Completed with Errors"
    else:
        batch.status = "Failed"
    batch.save(ignore_permissions=True)

    if alter_ids:
        settings = frappe.get_single("Windseal Sync Settings")
        max_aid = max(alter_ids)
        if max_aid > int(settings.last_alter_id or 0):
            settings.last_alter_id = max_aid
            settings.save(ignore_permissions=True)

    if counts["failed"] > 0:
        from windseal_core.utils.hooks import emit_n8n_alert

        emit_n8n_alert(
            event="tally.sync_batch_errors",
            message=f"Sync batch {batch.name} finished with {counts['failed']} failed record(s).",
            details={"batch_id": batch.name, "status": batch.status, "failed": counts["failed"]},
        )

    return {
        "batch_id": batch.name,
        "status": batch.status,
        "total_records": batch.total_records,
        **counts,
    }


def compute_erp_reconcile_rows(company: str = "") -> list[dict[str, Any]]:
    """Query MariaDB directly for Trial Balance, Receivables, Payables, and Stock snapshots."""
    import frappe

    target_company = company or frappe.defaults.get_global_default("company")
    rows: list[dict[str, Any]] = []

    tb = frappe.db.sql(
        """
        SELECT account AS reference_key, SUM(debit - credit) AS amount
        FROM `tabGL Entry`
        WHERE is_cancelled = 0 AND (%s = '' OR company = %s)
        GROUP BY account
        """,
        (target_company, target_company),
        as_dict=True,
    )
    for r in tb or []:
        rows.append(
            {
                "category": "Trial Balance",
                "reference_key": r["reference_key"],
                "reference_label": r["reference_key"],
                "amount": float(r["amount"] or 0.0),
            }
        )

    recv = frappe.db.sql(
        """
        SELECT customer AS reference_key, SUM(outstanding_amount) AS amount
        FROM `tabSales Invoice`
        WHERE docstatus = 1 AND tally_soft_deleted = 0 AND (%s = '' OR company = %s)
        GROUP BY customer
        """,
        (target_company, target_company),
        as_dict=True,
    )
    for r in recv or []:
        rows.append(
            {
                "category": "Receivables",
                "reference_key": r["reference_key"],
                "reference_label": r["reference_key"],
                "amount": float(r["amount"] or 0.0),
            }
        )

    pay = frappe.db.sql(
        """
        SELECT supplier AS reference_key, SUM(outstanding_amount) AS amount
        FROM `tabPurchase Invoice`
        WHERE docstatus = 1 AND tally_soft_deleted = 0 AND (%s = '' OR company = %s)
        GROUP BY supplier
        """,
        (target_company, target_company),
        as_dict=True,
    )
    for r in pay or []:
        rows.append(
            {
                "category": "Payables",
                "reference_key": r["reference_key"],
                "reference_label": r["reference_key"],
                "amount": float(r["amount"] or 0.0),
            }
        )

    stock = frappe.db.sql(
        """
        SELECT item_code AS reference_key, SUM(actual_qty) AS amount
        FROM `tabBin`
        GROUP BY item_code
        """,
        as_dict=True,
    )
    for r in stock or []:
        rows.append(
            {
                "category": "Stock",
                "reference_key": r["reference_key"],
                "reference_label": r["reference_key"],
                "amount": float(r["amount"] or 0.0),
            }
        )
    return rows


def retry_failed_sync_log(log_name: str) -> dict[str, Any]:
    """Re-attempt upserting a failed `Windseal Sync Log` from its saved `raw_payload_json`."""
    import frappe

    log_doc = frappe.get_doc("Windseal Sync Log", log_name)
    if log_doc.status != "Failed":
        frappe.throw(f"Sync log {log_name} is '{log_doc.status}', not Failed.")
    if not log_doc.raw_payload_json:
        frappe.throw(f"Sync log {log_name} has no raw_payload_json to replay.")

    payload = json.loads(log_doc.raw_payload_json)
    action, erp_name = _upsert_by_guid(
        log_doc.entity_type,
        payload,
        batch_name=log_doc.batch,
        idempotency_key=f"retry-{log_doc.name}",
    )
    log_doc.status = "Success" if action in ("created", "updated") else "Skipped"
    log_doc.erp_doctype = log_doc.entity_type
    log_doc.erp_name = erp_name
    log_doc.save(ignore_permissions=True)
    return {"log_name": log_doc.name, "action": action, "erp_name": erp_name}


def process_xml_backfill_chunk(
    xml_payload: str,
    *,
    tally_company: str = "",
    batch_id: str | None = None,
    chunk_size: int = 200,
) -> dict[str, Any]:
    """Parse a large Tally XML export and ingest in bounded chunks so RQ never locks long."""
    from windseal_core.adapters.tally.xml_parser import parse_tally_xml

    env = parse_tally_xml(xml_payload)
    company = tally_company or env.company
    summary = {"created": 0, "updated": 0, "skipped": 0, "failed": 0, "batches": []}

    def _chunk(seq: list[Any]) -> list[list[Any]]:
        return [seq[i : i + chunk_size] for i in range(0, len(seq), chunk_size)]

    for idx, part in enumerate(_chunk(list(env.ledgers)), start=1):
        res = ingest_mapped_records(
            source="Tally Backfill",
            entity_type="Ledger",
            tally_company=company,
            ledgers=part,
            batch_id=f"{batch_id}-LED-{idx}" if batch_id else None,
        )
        summary["batches"].append(res["batch_id"])
        for k in ("created", "updated", "skipped", "failed"):
            summary[k] += res[k]

    for idx, part in enumerate(_chunk(list(env.stock_items)), start=1):
        res = ingest_mapped_records(
            source="Tally Backfill",
            entity_type="Item",
            tally_company=company,
            stock_items=part,
            batch_id=f"{batch_id}-ITM-{idx}" if batch_id else None,
        )
        summary["batches"].append(res["batch_id"])
        for k in ("created", "updated", "skipped", "failed"):
            summary[k] += res[k]

    for idx, part in enumerate(_chunk(list(env.vouchers)), start=1):
        res = ingest_mapped_records(
            source="Tally Backfill",
            entity_type="Voucher",
            tally_company=company,
            vouchers=part,
            batch_id=f"{batch_id}-VCH-{idx}" if batch_id else None,
        )
        summary["batches"].append(res["batch_id"])
        for k in ("created", "updated", "skipped", "failed"):
            summary[k] += res[k]

    return summary


def apply_guid_deletions(doctype: str, active_tally_guids: list[str]) -> dict[str, Any]:
    """Soft-delete ERPNext records whose `tally_guid` vanished from Tally."""
    import frappe

    erp_rows = frappe.get_all(
        doctype,
        filters={"tally_guid": ["is", "set"], "tally_soft_deleted": 0},
        fields=["name", "tally_guid"],
        limit_page_length=0,
    )
    guid_to_name = {row.tally_guid: row.name for row in erp_rows}
    missing = compute_guid_deletions(guid_to_name.keys(), active_tally_guids)

    for guid in missing:
        name = guid_to_name[guid]
        frappe.db.set_value(
            doctype,
            name,
            {"tally_soft_deleted": 1, "sync_state": "Soft Deleted"},
            update_modified=True,
        )
        frappe.get_doc(
            {
                "doctype": "Windseal Sync Log",
                "entity_type": doctype,
                "tally_guid": guid,
                "erp_doctype": doctype,
                "erp_name": name,
                "action": "Soft Delete",
                "status": "Success",
            }
        ).insert(ignore_permissions=True)

    return {"doctype": doctype, "soft_deleted_count": len(missing), "guids": missing}


def create_reconcile_report(
    *,
    report_date: str,
    tally_rows: list[dict[str, Any]],
    erp_rows: list[dict[str, Any]],
    company: str = "",
    period_from: str = "",
    period_to: str = "",
    sync_batch: str = "",
) -> dict[str, Any]:
    """Persist a `Windseal Reconcile Report` comparing Tally vs ERPNext snapshots."""
    import frappe
    from frappe.utils import now_datetime

    settings = frappe.get_single("Windseal Sync Settings")
    tolerance = float(settings.reconcile_tolerance if settings.reconcile_tolerance is not None else 1.0)
    result = reconcile_snapshots(tally_rows, erp_rows, tolerance=tolerance)

    doc = frappe.get_doc(
        {
            "doctype": "Windseal Reconcile Report",
            "report_date": report_date,
            "company": company or frappe.defaults.get_global_default("company"),
            "period_from": period_from or None,
            "period_to": period_to or None,
            "sync_batch": sync_batch or None,
            "tolerance": tolerance,
            "overall_status": result["overall_status"],
            "total_variance": result["total_variance"],
            "drift_line_count": result["drift_line_count"],
            "lines": result["lines"],
        }
    )
    doc.insert(ignore_permissions=True)

    settings.last_reconcile_at = now_datetime()
    settings.last_reconcile_status = result["overall_status"]
    settings.save(ignore_permissions=True)

    return {
        "report_name": doc.name,
        "overall_status": doc.overall_status,
        "total_variance": doc.total_variance,
        "drift_line_count": doc.drift_line_count,
    }
