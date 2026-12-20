"""Seed realistic demo data for frontend & staging integration before live Tally access.

Run via:
    bench --site <site> execute windseal_core.demo.seed_demo_data
"""

from __future__ import annotations

from typing import Any


def seed_demo_data() -> dict[str, Any]:
    """Idempotently seed sample mappings, masters, leads, sync batch, and reconcile report."""
    import frappe
    from frappe.utils import today

    created = {"mappings": 0, "customers": 0, "suppliers": 0, "leads": 0, "reconcile_reports": 0}

    sample_mappings = [
        ("Voucher Type", "Tax Invoice", "Sales Invoice", "Sales Invoice"),
        ("Voucher Type", "Sales", "Sales Invoice", "Sales Invoice"),
        ("Voucher Type", "Purchase", "Purchase Invoice", "Purchase Invoice"),
        ("Voucher Type", "Receipt", "Payment Entry", "Receive"),
        ("Voucher Type", "Payment", "Payment Entry", "Pay"),
        ("Party Group", "Sundry Debtors", "Customer", "Customer"),
        ("Party Group", "Sundry Creditors", "Supplier", "Supplier"),
    ]
    for m_type, t_name, e_dt, e_name in sample_mappings:
        if not frappe.db.exists(
            "Windseal Tally Mapping",
            {"mapping_type": m_type, "tally_name": t_name, "tally_company": "*"},
        ):
            frappe.get_doc(
                {
                    "doctype": "Windseal Tally Mapping",
                    "mapping_type": m_type,
                    "direction": "Tally to ERPNext",
                    "tally_company": "*",
                    "tally_name": t_name,
                    "erp_doctype": e_dt,
                    "erp_name": e_name,
                    "is_active": 1,
                    "notes": "Seeded default standard Tally mapping.",
                }
            ).insert(ignore_permissions=True)
            created["mappings"] += 1

    sample_customers = [
        ("Acme Industrial Seals", "27AABCU9603R1ZM", "demo-cust-001"),
        ("Horizon HVAC Systems", "29ABCDE1234F1Z5", "demo-cust-002"),
    ]
    for cname, gstin, guid in sample_customers:
        if not frappe.db.exists("Customer", {"tally_guid": guid}):
            doc = frappe.get_doc(
                {
                    "doctype": "Customer",
                    "customer_name": cname,
                    "customer_type": "Company",
                    "gstin": gstin,
                    "tally_guid": guid,
                    "tally_source": "Windseal Demo",
                    "tally_alter_id": 100,
                    "sync_state": "Synced",
                }
            )
            doc.flags.from_tally_adapter = True
            doc.insert(ignore_permissions=True)
            created["customers"] += 1

    sample_suppliers = [
        ("Apex Rubber Components", "27AAACR5055K1Z7", "demo-supp-001"),
    ]
    for sname, gstin, guid in sample_suppliers:
        if not frappe.db.exists("Supplier", {"tally_guid": guid}):
            doc = frappe.get_doc(
                {
                    "doctype": "Supplier",
                    "supplier_name": sname,
                    "supplier_type": "Company",
                    "gstin": gstin,
                    "tally_guid": guid,
                    "tally_source": "Windseal Demo",
                    "tally_alter_id": 101,
                    "sync_state": "Synced",
                }
            )
            doc.flags.from_tally_adapter = True
            doc.insert(ignore_permissions=True)
            created["suppliers"] += 1

    if not frappe.db.exists("Lead", {"email_id": "procurement@demo-windseal.example"}):
        frappe.get_doc(
            {
                "doctype": "Lead",
                "lead_name": "Demo Buyer",
                "company_name": "Metro Facade Builders",
                "email_id": "procurement@demo-windseal.example",
                "mobile_no": "+919999900001",
                "status": "Open",
            }
        ).insert(ignore_permissions=True)
        created["leads"] += 1

    if not frappe.db.exists("Windseal Sync Batch", "DEMO-BATCH-001"):
        frappe.get_doc(
            {
                "doctype": "Windseal Sync Batch",
                "batch_id": "DEMO-BATCH-001",
                "source": "Tally Backfill",
                "tally_company": "Windseal Demo",
                "entity_type": "Mixed",
                "status": "Completed",
                "from_alter_id": 100,
                "to_alter_id": 101,
                "total_records": 3,
                "created_count": 3,
            }
        ).insert(ignore_permissions=True)

    if not frappe.db.count("Windseal Reconcile Report"):
        frappe.get_doc(
            {
                "doctype": "Windseal Reconcile Report",
                "report_date": today(),
                "sync_batch": "DEMO-BATCH-001",
                "tolerance": 1.0,
                "lines": [
                    {
                        "category": "Trial Balance",
                        "reference_key": "Sales",
                        "reference_label": "Sales Accounts",
                        "tally_amount": 250000.0,
                        "erp_amount": 250000.0,
                    },
                    {
                        "category": "Receivables",
                        "reference_key": "Acme Industrial Seals",
                        "reference_label": "Acme Industrial Seals",
                        "tally_amount": 45000.0,
                        "erp_amount": 44999.5,
                    },
                ],
                "notes": "Sample reconciliation report for frontend integration testing.",
            }
        ).insert(ignore_permissions=True)
        created["reconcile_reports"] += 1

    return created
