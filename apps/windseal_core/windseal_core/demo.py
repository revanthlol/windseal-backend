"""Seed realistic Windseal Hardware Industries demo data for staging & frontend work.

Run via:
    bench --site <site> execute windseal_core.demo.seed_demo_data
"""

from __future__ import annotations

from typing import Any

from windseal_core.domain import DEFAULT_WARRANTY_DAYS, bootstrap_domain

DEMO_ITEMS: tuple[dict[str, Any], ...] = (
    {
        "item_code": "WS-RLR-ADJ-120",
        "item_name": "Heavy-Duty Adjustable Sliding Door Roller (120 kg)",
        "item_group": "Rollers & Wheels",
        "brand": "Windseal",
        "stock_uom": "Pair",
        "gst_hsn_code": "830241",
        "standard_rate": 420.0,
        "warranty_period": DEFAULT_WARRANTY_DAYS,
        "ws_system_type": "Sliding",
        "ws_material": "SS 304",
        "ws_finish": "Silver",
        "ws_profile_series": "80mm",
        "ws_size_mm": "4-Wheel",
        "ws_load_capacity_kg": 120.0,
        "ws_pack_qty": 10,
        "ws_is_manufactured": 1,
        "tally_guid": "demo-itm-001",
    },
    {
        "item_code": "WS-MSH-NYL-75",
        "item_name": "Mesh Roller Nylon Frame 7.5mm",
        "item_group": "Rollers & Wheels",
        "brand": "Windseal",
        "stock_uom": "Nos",
        "gst_hsn_code": "830241",
        "standard_rate": 38.0,
        "warranty_period": DEFAULT_WARRANTY_DAYS,
        "ws_system_type": "Sliding",
        "ws_material": "Nylon",
        "ws_finish": "Black",
        "ws_profile_series": "60mm",
        "ws_size_mm": "7.5mm",
        "ws_load_capacity_kg": 25.0,
        "ws_pack_qty": 100,
        "ws_is_manufactured": 1,
        "tally_guid": "demo-itm-002",
    },
    {
        "item_code": "WS-ESP-SLD-800",
        "item_name": "Sliding ESPAG Multipoint Lock 800mm",
        "item_group": "ESPAG & Multipoint Locks",
        "brand": "Windseal",
        "stock_uom": "Set",
        "gst_hsn_code": "830140",
        "standard_rate": 295.0,
        "warranty_period": DEFAULT_WARRANTY_DAYS,
        "ws_system_type": "Sliding",
        "ws_material": "Zinc Alloy",
        "ws_finish": "Zinc Plated",
        "ws_profile_series": "60mm",
        "ws_size_mm": "800mm",
        "ws_load_capacity_kg": 0.0,
        "ws_pack_qty": 20,
        "ws_is_manufactured": 1,
        "tally_guid": "demo-itm-003",
    },
    {
        "item_code": "WS-HDL-CSM-WHT",
        "item_name": "Casement Spindle Handle (White Powder Coated)",
        "item_group": "Handles & Locks",
        "brand": "Windseal",
        "stock_uom": "Nos",
        "gst_hsn_code": "830241",
        "standard_rate": 165.0,
        "warranty_period": DEFAULT_WARRANTY_DAYS,
        "ws_system_type": "Casement",
        "ws_material": "Aluminium",
        "ws_finish": "White",
        "ws_profile_series": "60mm",
        "ws_size_mm": "35mm spindle",
        "ws_load_capacity_kg": 0.0,
        "ws_pack_qty": 25,
        "ws_is_manufactured": 1,
        "tally_guid": "demo-itm-004",
    },
    {
        "item_code": "SG-TT-GEAR-100",
        "item_name": "SIEGENIA Tilt & Turn Gear Mechanism",
        "item_group": "Tilt & Turn Systems",
        "brand": "SIEGENIA",
        "stock_uom": "Set",
        "gst_hsn_code": "830241",
        "standard_rate": 2150.0,
        "warranty_period": DEFAULT_WARRANTY_DAYS,
        "ws_system_type": "Tilt & Turn",
        "ws_material": "Steel",
        "ws_finish": "Silver",
        "ws_profile_series": "70mm",
        "ws_size_mm": "Standard",
        "ws_load_capacity_kg": 100.0,
        "ws_pack_qty": 5,
        "ws_is_manufactured": 0,
        "tally_guid": "demo-itm-005",
    },
    {
        "item_code": "WK-SIL-WHT-280",
        "item_name": "Wacker Weatherproof Silicone Sealant 280ml (White)",
        "item_group": "Silicone & Sealants",
        "brand": "Wacker",
        "stock_uom": "Nos",
        "gst_hsn_code": "321410",
        "standard_rate": 195.0,
        "warranty_period": 365,
        "ws_system_type": "Universal",
        "ws_material": "Silicone",
        "ws_finish": "White",
        "ws_profile_series": "Universal",
        "ws_size_mm": "280ml",
        "ws_load_capacity_kg": 0.0,
        "ws_pack_qty": 24,
        "ws_is_manufactured": 0,
        "tally_guid": "demo-itm-006",
    },
    {
        "item_code": "WS-WLP-69",
        "item_name": "Weatherstrip Wool Pile 6.9mm",
        "item_group": "Gaskets & Wool Pile",
        "brand": "Windseal",
        "stock_uom": "Roll",
        "gst_hsn_code": "591190",
        "standard_rate": 890.0,
        "warranty_period": DEFAULT_WARRANTY_DAYS,
        "ws_system_type": "Sliding",
        "ws_material": "Nylon",
        "ws_finish": "Black",
        "ws_profile_series": "60mm",
        "ws_size_mm": "6.9mm",
        "ws_load_capacity_kg": 0.0,
        "ws_pack_qty": 4,
        "ws_is_manufactured": 1,
        "tally_guid": "demo-itm-007",
    },
)


def seed_demo_data() -> dict[str, Any]:
    """Idempotently seed domain hierarchy + authentic Windseal Hardware sample records."""
    import frappe
    from frappe.utils import today

    domain_counts = bootstrap_domain()
    created = {
        "domain": domain_counts,
        "mappings": 0,
        "items": 0,
        "customers": 0,
        "suppliers": 0,
        "leads": 0,
        "reconcile_reports": 0,
    }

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
                    "notes": "Seeded standard Tally mapping.",
                }
            ).insert(ignore_permissions=True)
            created["mappings"] += 1

    for item in DEMO_ITEMS:
        if not frappe.db.exists("Item", item["item_code"]):
            doc = frappe.get_doc(
                {
                    "doctype": "Item",
                    "is_stock_item": 1,
                    "tally_source": "Windseal Demo",
                    "tally_alter_id": 100,
                    "sync_state": "Synced",
                    **item,
                }
            )
            doc.flags.from_tally_adapter = True
            doc.insert(ignore_permissions=True)
            created["items"] += 1

    sample_customers = [
        ("Deccan uPVC Fabricators", "Fabricator", "Telangana", "36AABCU9603R1ZM", "Gold", "demo-cust-001"),
        ("Yelahanka Fenestration Pvt Ltd", "Distributor", "Karnataka", "29ABCDE1234F1Z5", "Key Account", "demo-cust-002"),
        ("Hooghly Window Works", "Dealer", "East India", "19AACCH4432L1Z1", "Silver", "demo-cust-003"),
    ]
    for cname, cgroup, territory, gstin, tier, guid in sample_customers:
        if not frappe.db.exists("Customer", {"tally_guid": guid}):
            doc = frappe.get_doc(
                {
                    "doctype": "Customer",
                    "customer_name": cname,
                    "customer_group": cgroup,
                    "territory": territory,
                    "customer_type": "Company",
                    "gstin": gstin,
                    "ws_credit_tier": tier,
                    "tally_guid": guid,
                    "tally_source": "Windseal Demo",
                    "tally_alter_id": 101,
                    "sync_state": "Synced",
                }
            )
            doc.flags.from_tally_adapter = True
            doc.insert(ignore_permissions=True)
            created["customers"] += 1

    if not frappe.db.exists("Supplier", {"tally_guid": "demo-supp-001"}):
        doc = frappe.get_doc(
            {
                "doctype": "Supplier",
                "supplier_name": "Medchal Zinc Castings Pvt Ltd",
                "supplier_type": "Company",
                "gstin": "36AAACR5055K1Z7",
                "tally_guid": "demo-supp-001",
                "tally_source": "Windseal Demo",
                "tally_alter_id": 102,
                "sync_state": "Synced",
            }
        )
        doc.flags.from_tally_adapter = True
        doc.insert(ignore_permissions=True)
        created["suppliers"] += 1

    if not frappe.db.exists("Lead", {"email_id": "procurement@metrofacade.example"}):
        frappe.get_doc(
            {
                "doctype": "Lead",
                "lead_name": "Arjun Mehta",
                "company_name": "Metro Facade Builders",
                "email_id": "procurement@metrofacade.example",
                "mobile_no": "+919999900001",
                "source": "Website Enquiry",
                "status": "Open",
                "ws_project_name": "Gachibowli Towers Phase 2",
                "ws_estimated_openings": 420,
                "ws_product_interest": "Sliding ESPAG, Heavy-Duty Rollers, Wacker Silicone",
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
                "to_alter_id": 102,
                "total_records": 11,
                "created_count": 11,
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
                        "reference_label": "Hardware Sales Accounts",
                        "tally_amount": 1250000.0,
                        "erp_amount": 1250000.0,
                    },
                    {
                        "category": "Receivables",
                        "reference_key": "Deccan uPVC Fabricators",
                        "reference_label": "Deccan uPVC Fabricators",
                        "tally_amount": 185000.0,
                        "erp_amount": 184999.5,
                    },
                    {
                        "category": "Stock",
                        "reference_key": "WS-RLR-ADJ-120",
                        "reference_label": "Heavy-Duty Adjustable Door Roller",
                        "tally_amount": 320.0,
                        "erp_amount": 320.0,
                    },
                ],
                "notes": "Sample reconciliation report for frontend integration testing.",
            }
        ).insert(ignore_permissions=True)
        created["reconcile_reports"] += 1

    return created
