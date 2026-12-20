"""Tally agent ingest endpoints (restricted to Windseal Tally Agent / Admin roles)."""

from __future__ import annotations

import json
from typing import Any

import frappe

from windseal_core.adapters.tally.models import (
    TallyLedger,
    TallyStockItem,
    TallyVoucher,
    TallyVoucherLine,
)
from windseal_core.adapters.tally.service import (
    apply_guid_deletions,
    compute_erp_reconcile_rows,
    create_reconcile_report,
    ingest_mapped_records,
)
from windseal_core.adapters.tally.xml_parser import parse_tally_xml
from windseal_core.utils.auth import TALLY_INGEST_ROLES, require_roles
from windseal_core.utils.gateway import mutate
from windseal_core.utils.ownership import CONTROLLED_ENTITIES


def _parse_json_arg(val: str | Any, label: str) -> Any:
    if not isinstance(val, str):
        return val
    try:
        return json.loads(val)
    except json.JSONDecodeError as exc:
        frappe.throw(f"Invalid JSON for {label}: {exc}", frappe.ValidationError)


@frappe.whitelist(methods=["POST"])
def heartbeat(
    status: str = "Online",
    last_alter_id: int | None = None,
    company: str = "",
) -> dict[str, Any]:
    """Receive 15-second heartbeat from the office Tally Go sync agent."""
    require_roles(TALLY_INGEST_ROLES)
    from frappe.utils import now_datetime

    allowed_statuses = {"Online", "Tally Offline", "Company Not Loaded", "Dialog Open"}
    if status not in allowed_statuses:
        frappe.throw(f"Invalid agent status: {status}", frappe.ValidationError)

    settings = frappe.get_single("Windseal Sync Settings")
    settings.tally_agent_status = status
    settings.last_heartbeat_at = now_datetime()
    if company and not settings.tally_company_name:
        settings.tally_company_name = company
    if last_alter_id is not None and int(last_alter_id) > int(settings.last_alter_id or 0):
        settings.last_alter_id = int(last_alter_id)
    settings.save(ignore_permissions=True)

    return {
        "ok": True,
        "sync_enabled": bool(settings.sync_enabled),
        "poll_interval_seconds": int(settings.poll_interval_seconds or 15),
        "last_alter_id": int(settings.last_alter_id or 0),
        "write_back_enabled": bool(settings.write_back_enabled),
    }


@frappe.whitelist(methods=["POST"])
def ingest_xml(
    xml_payload: str,
    source: str = "Tally Delta",
    entity_type: str = "Mixed",
    tally_company: str = "",
    batch_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Parse raw Tally XML inside the isolated adapter and ingest idempotently."""
    if not xml_payload or not xml_payload.strip():
        frappe.throw("xml_payload is required.", frappe.ValidationError)

    def _run() -> dict[str, Any]:
        env = parse_tally_xml(xml_payload)
        return ingest_mapped_records(
            source=source,
            entity_type=entity_type,
            tally_company=tally_company or env.company,
            ledgers=list(env.ledgers),
            stock_items=list(env.stock_items),
            vouchers=list(env.vouchers),
            batch_id=batch_id,
            idempotency_key=idempotency_key,
        )

    return mutate(
        roles=TALLY_INGEST_ROLES,
        endpoint="windseal_core.api.v1.ingest.ingest_xml",
        payload={
            "source": source,
            "entity_type": entity_type,
            "tally_company": tally_company,
            "xml_payload": xml_payload,
        },
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def ingest_batch(
    records: str | dict[str, Any],
    source: str = "Tally Delta",
    entity_type: str = "Mixed",
    tally_company: str = "",
    batch_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Ingest normalized JSON records (ledgers, stock_items, vouchers)."""
    data = _parse_json_arg(records, "records") or {}

    def _run() -> dict[str, Any]:
        ledgers = [TallyLedger(**r) for r in data.get("ledgers", [])]
        stock_items = [TallyStockItem(**r) for r in data.get("stock_items", [])]
        vouchers = [
            TallyVoucher(
                **{
                    **r,
                    "ledger_lines": tuple(TallyVoucherLine(**ln) for ln in r.get("ledger_lines", [])),
                    "inventory_lines": tuple(
                        TallyVoucherLine(**ln) for ln in r.get("inventory_lines", [])
                    ),
                }
            )
            for r in data.get("vouchers", [])
        ]
        return ingest_mapped_records(
            source=source,
            entity_type=entity_type,
            tally_company=tally_company,
            ledgers=ledgers,
            stock_items=stock_items,
            vouchers=vouchers,
            batch_id=batch_id,
            idempotency_key=idempotency_key,
        )

    return mutate(
        roles=TALLY_INGEST_ROLES,
        endpoint="windseal_core.api.v1.ingest.ingest_batch",
        payload={"source": source, "entity_type": entity_type, "records": data},
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def reconcile_deletes(
    doctype: str,
    active_tally_guids: str | list[str],
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Soft-delete ERPNext records whose GUID vanished from Tally."""
    if doctype not in CONTROLLED_ENTITIES:
        frappe.throw(
            f"reconcile_deletes is restricted to controlled entities; got '{doctype}'.",
            frappe.PermissionError,
        )
    guids = _parse_json_arg(active_tally_guids, "active_tally_guids")
    if not isinstance(guids, list):
        frappe.throw("active_tally_guids must be a list of strings.", frappe.ValidationError)

    return mutate(
        roles=TALLY_INGEST_ROLES,
        endpoint="windseal_core.api.v1.ingest.reconcile_deletes",
        payload={"doctype": doctype, "active_tally_guids": sorted(guids)},
        handler=lambda: apply_guid_deletions(doctype, guids),
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def enqueue_backfill(
    xml_payload: str,
    tally_company: str = "",
    batch_prefix: str = "",
    chunk_size: int = 200,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Queue a chunked Tally XML backfill on the `long` RQ worker so HTTP requests return fast."""
    if not xml_payload or not xml_payload.strip():
        frappe.throw("xml_payload is required.", frappe.ValidationError)
    size = min(max(10, int(chunk_size or 200)), 500)
    batch_id = batch_prefix or f"WS-BF-{frappe.generate_hash(length=8).upper()}"

    def _run() -> dict[str, Any]:
        frappe.enqueue(
            "windseal_core.adapters.tally.service.process_xml_backfill_chunk",
            queue="long",
            timeout=3600,
            xml_payload=xml_payload,
            tally_company=tally_company,
            batch_id=batch_id,
            chunk_size=size,
        )
        return {"queued": True, "batch_prefix": batch_id, "chunk_size": size}

    return mutate(
        roles=TALLY_INGEST_ROLES,
        endpoint="windseal_core.api.v1.ingest.enqueue_backfill",
        payload={"batch_prefix": batch_id, "tally_company": tally_company, "size": len(xml_payload)},
        handler=_run,
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["POST"])
def submit_reconcile_snapshot(
    report_date: str,
    tally_rows: str | list[dict[str, Any]],
    erp_rows: str | list[dict[str, Any]] | None = None,
    company: str = "",
    period_from: str = "",
    period_to: str = "",
    sync_batch: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Persist a reconciliation report; computes ERP rows directly from MariaDB when omitted."""
    t_rows = _parse_json_arg(tally_rows, "tally_rows")
    e_rows = (
        _parse_json_arg(erp_rows, "erp_rows")
        if erp_rows is not None
        else compute_erp_reconcile_rows(company=company)
    )

    return mutate(
        roles=TALLY_INGEST_ROLES,
        endpoint="windseal_core.api.v1.ingest.submit_reconcile_snapshot",
        payload={
            "report_date": report_date,
            "tally_rows": t_rows,
            "erp_rows": e_rows,
            "sync_batch": sync_batch,
        },
        handler=lambda: create_reconcile_report(
            report_date=report_date,
            tally_rows=t_rows,
            erp_rows=e_rows,
            company=company,
            period_from=period_from,
            period_to=period_to,
            sync_batch=sync_batch,
        ),
        idempotency_key=idempotency_key,
    )


@frappe.whitelist(methods=["GET"])
def pending_outbox(limit: int = 20) -> dict[str, Any]:
    """Poll pending ERPNext -> Tally outbox commands (only active when write-back is enabled)."""
    require_roles(TALLY_INGEST_ROLES)
    settings = frappe.get_single("Windseal Sync Settings")
    if not settings.write_back_enabled:
        return {"write_back_enabled": False, "items": []}

    rows = frappe.get_all(
        "Windseal Tally Outbox",
        filters={"status": "Pending"},
        fields=["name", "reference_id", "entity_type", "erp_doctype", "erp_name", "action", "payload_xml", "attempts"],
        order_by="creation asc",
        limit_page_length=min(max(1, int(limit or 20)), 100),
    )
    return {"write_back_enabled": True, "items": rows}


@frappe.whitelist(methods=["POST"])
def ack_outbox(
    reference_id: str,
    status: str,
    confirmed_tally_guid: str = "",
    error_message: str = "",
) -> dict[str, Any]:
    """Acknowledge dispatch or read-path GUID confirmation of an outbox record."""
    require_roles(TALLY_INGEST_ROLES)
    if status not in ("Dispatched", "Confirmed", "Failed"):
        frappe.throw("status must be Dispatched, Confirmed, or Failed.", frappe.ValidationError)

    doc = frappe.get_doc("Windseal Tally Outbox", reference_id)
    doc.attempts = int(doc.attempts or 0) + (1 if status == "Dispatched" else 0)
    doc.status = status
    if confirmed_tally_guid:
        doc.confirmed_tally_guid = confirmed_tally_guid
    if error_message:
        doc.last_error = error_message
    doc.save(ignore_permissions=True)
    return {"reference_id": doc.reference_id, "status": doc.status}
