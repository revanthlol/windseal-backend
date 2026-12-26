"""Seed realistic Windseal Hardware Industries demo data for staging & frontend work.

Run via:
    bench --site <site> execute windseal_core.demo.seed_demo_data
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from windseal_core.domain import BRANCHES, COMPANY_NAME, DEFAULT_WARRANTY_DAYS, bootstrap_domain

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

DEMO_STAFF: tuple[dict[str, str], ...] = (
    {"full_name": "Charan Kumar", "email": "charan@windseal.local", "phone": "+91 98765 43210", "wh": "Bachupally Head Office", "department": "Operations", "role_title": "Branch Manager", "status": "Active"},
    {"full_name": "Kavya Sharma", "email": "kavya@windseal.local", "phone": "+91 98765 43211", "wh": "Bachupally Head Office", "department": "Accounts", "role_title": "Senior Accountant", "status": "Active"},
    {"full_name": "Suresh Reddy", "email": "suresh@windseal.local", "phone": "+91 98490 11223", "wh": "Bowrampet Factory", "department": "Operations", "role_title": "Plant Lead", "status": "Active"},
    {"full_name": "Ananya Rao", "email": "ananya@windseal.local", "phone": "+91 98490 33445", "wh": "LB Nagar Branch", "department": "Sales", "role_title": "Branch Sales Lead", "status": "Active"},
    {"full_name": "Rohan Nair", "email": "rohan@windseal.local", "phone": "+91 91234 56789", "wh": "Bengaluru Yelahanka Branch", "department": "Sales", "role_title": "Regional Manager", "status": "Active"},
    {"full_name": "Vikram Gowda", "email": "vikram@windseal.local", "phone": "+91 91234 56790", "wh": "Bengaluru Yelahanka Branch", "department": "Inventory", "role_title": "Warehouse Supervisor", "status": "On Leave"},
    {"full_name": "Meera Sen", "email": "meera@windseal.local", "phone": "+91 99887 66544", "wh": "Kolkata Hooghly Branch", "department": "Sales", "role_title": "East Zone Lead", "status": "Active"},
)

DEMO_USERS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("admin@windseal.local", "Windseal Admin", "windseal-demo", ("Windseal Admin", "System Manager")),
    ("sales@windseal.local", "Windseal Sales", "windseal-demo", ("Windseal Sales",)),
    ("accounts@windseal.local", "Windseal Accounts", "windseal-demo", ("Windseal Accounts",)),
)


def _warehouse_id(warehouse_name: str, company: str) -> str | None:
    import frappe

    return frappe.db.get_value(
        "Warehouse",
        {"warehouse_name": warehouse_name, "company": company},
        "name",
    )


def _seed_demo_users() -> int:
    import frappe
    from frappe.utils.password import update_password

    count = 0
    for email, full_name, pwd, roles in DEMO_USERS:
        if not frappe.db.exists("User", email):
            user = frappe.get_doc(
                {
                    "doctype": "User",
                    "email": email,
                    "first_name": full_name,
                    "enabled": 1,
                    "user_type": "System User",
                    "send_welcome_email": 0,
                }
            )
            for role in roles:
                user.append("roles", {"role": role})
            user.insert(ignore_permissions=True)
            update_password(email, pwd)
            count += 1
    return count


def _ensure_company_and_fiscal_year(company_name: str) -> str:
    """Create the default Windseal Company and active Fiscal Year on fresh headless sites."""
    import frappe

    if not frappe.db.exists("Company", company_name):
        first_company = frappe.db.get_value("Company", {}, "name")
        if first_company:
            company_name = str(first_company)
        else:
            from erpnext.setup.setup_wizard.setup_wizard import setup_complete

            today_dt = date.today()
            fy_start_year = today_dt.year if today_dt.month >= 4 else today_dt.year - 1
            setup_complete(
                frappe._dict(
                    {
                        "currency": "INR",
                        "country": "India",
                        "company_name": company_name,
                        "company_abbr": "WHI",
                        "fy_start_date": f"{fy_start_year}-04-01",
                        "fy_end_date": f"{fy_start_year + 1}-03-31",
                        "chart_of_accounts": "Standard",
                        "domain": "Manufacturing",
                        "bank_account": "HDFC Bank",
                    }
                )
            )

    return company_name


def seed_demo_data(erp_writable: int = 0) -> dict[str, Any]:
    """Idempotently seed domain hierarchy, staff, stock, transactions, and demo users."""
    import frappe
    from frappe.utils import today

    preferred = frappe.defaults.get_global_default("company") or COMPANY_NAME
    company = _ensure_company_and_fiscal_year(preferred)

    domain_counts = bootstrap_domain(company=company)
    created: dict[str, Any] = {
        "company": company,
        "domain": domain_counts,
        "users": _seed_demo_users(),
        "mappings": 0,
        "items": 0,
        "customers": 0,
        "suppliers": 0,
        "staff": 0,
        "leads": 0,
        "stock_entries": 0,
        "sales_invoices": 0,
        "payment_entries": 0,
        "sales_orders": 0,
        "reconcile_reports": 0,
    }

    if int(bool(erp_writable)):
        settings = frappe.get_single("Windseal Sync Settings")
        for row in settings.get("ownership_rules") or []:
            row.owner_system = "ERPNext"
        settings.save(ignore_permissions=True)

    # Ensure Windseal branch metadata is stamped onto existing seeded Warehouses.
    for branch in BRANCHES:
        wh_id = _warehouse_id(branch["warehouse_name"], company)
        if wh_id:
            frappe.db.set_value(
                "Warehouse",
                wh_id,
                {
                    "ws_is_windseal_branch": 1,
                    "ws_branch_role": branch["role"],
                    "ws_branch_manager": branch["manager"],
                    "ws_branch_phone": branch["phone"],
                    "ws_branch_address": branch["address"],
                },
                update_modified=False,
            )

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
        hsn = item.get("gst_hsn_code")
        if hsn and frappe.db.exists("DocType", "GST HSN Code") and not frappe.db.exists("GST HSN Code", hsn):
            frappe.get_doc(
                {"doctype": "GST HSN Code", "hsn_code": hsn, "description": item["item_name"]}
            ).insert(ignore_permissions=True)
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
        ("Deccan uPVC Fabricators", "Fabricator", "Telangana", "36AABCU9603R1ZO", "Gold", "Bachupally Head Office", "sales@deccanupvc.example", "+919849000101", "demo-cust-001"),
        ("Yelahanka Fenestration Pvt Ltd", "Distributor", "Karnataka", "29ABCDE1234F1ZW", "Key Account", "Bengaluru Yelahanka Branch", "orders@yelahankafen.example", "+919845000202", "demo-cust-002"),
        ("Hooghly Window Works", "Dealer", "East India", "19AACCH4432L1ZF", "Silver", "Kolkata Hooghly Branch", "accounts@hooghlywin.example", "+919830000303", "demo-cust-003"),
        ("Charminar Builders & Facades", "Builder / Project", "Telangana", "36AAACC1111B1ZP", "Gold", "LB Nagar Branch", "procurement@charminar.example", "+919848000404", "demo-cust-004"),
    ]
    for cname, cgroup, territory, gstin, tier, wh_name, email, phone, guid in sample_customers:
        if not frappe.db.exists("Customer", {"tally_guid": guid}):
            wh_id = _warehouse_id(wh_name, company)
            doc = frappe.get_doc(
                {
                    "doctype": "Customer",
                    "customer_name": cname,
                    "customer_group": cgroup,
                    "territory": territory,
                    "customer_type": "Company",
                    "gstin": gstin,
                    "email_id": email,
                    "mobile_no": phone,
                    "ws_credit_tier": tier,
                    "ws_preferred_branch": wh_id,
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
                "gstin": "36AAACR5055K1Z8",
                "tally_guid": "demo-supp-001",
                "tally_source": "Windseal Demo",
                "tally_alter_id": 102,
                "sync_state": "Synced",
            }
        )
        doc.flags.from_tally_adapter = True
        doc.insert(ignore_permissions=True)
        created["suppliers"] += 1

    for st in DEMO_STAFF:
        wh_id = _warehouse_id(st["wh"], company)
        if wh_id and not frappe.db.exists("Windseal Branch Staff", {"email": st["email"]}):
            frappe.get_doc(
                {
                    "doctype": "Windseal Branch Staff",
                    "full_name": st["full_name"],
                    "email": st["email"],
                    "phone": st["phone"],
                    "branch": wh_id,
                    "department": st["department"],
                    "role_title": st["role_title"],
                    "status": st["status"],
                    "joined_date": today(),
                }
            ).insert(ignore_permissions=True)
            created["staff"] += 1

    if not frappe.db.exists("Lead", {"email_id": "procurement@metrofacade.example"}):
        from windseal_core.api.v1.crm import ensure_utm_source

        ensure_utm_source("Website Enquiry")
        frappe.get_doc(
            {
                "doctype": "Lead",
                "lead_name": "Arjun Mehta",
                "company_name": "Metro Facade Builders",
                "email_id": "procurement@metrofacade.example",
                "mobile_no": "+919999900001",
                "utm_source": "Website Enquiry",
                "status": "Open",
                "ws_preferred_branch": _warehouse_id("Bachupally Head Office", company),
                "ws_project_name": "Gachibowli Towers Phase 2",
                "ws_estimated_openings": 420,
                "ws_product_interest": "Sliding ESPAG, Heavy-Duty Rollers, Wacker Silicone",
            }
        ).insert(ignore_permissions=True)
        created["leads"] += 1

    # Seed opening stock across branches (including intentional low-stock bins <= 10 for alerts).
    if frappe.db.exists("Company", company) and not frappe.db.count("Bin"):
        stock_plan = [
            ("Bachupally Head Office", [("WS-RLR-ADJ-120", 140, 420), ("WS-ESP-SLD-800", 85, 295), ("WK-SIL-WHT-280", 8, 195)]),
            ("Bowrampet Factory", [("WS-RLR-ADJ-120", 320, 420), ("WS-MSH-NYL-75", 6, 38), ("WS-WLP-69", 45, 890)]),
            ("LB Nagar Branch", [("WS-HDL-CSM-WHT", 95, 165), ("WS-ESP-SLD-800", 7, 295)]),
            ("Bengaluru Yelahanka Branch", [("SG-TT-GEAR-100", 30, 2150), ("WS-RLR-ADJ-120", 52, 420)]),
            ("Kolkata Hooghly Branch", [("WS-WLP-69", 28, 890), ("WK-SIL-WHT-280", 9, 195)]),
        ]
        for wh_name, lines in stock_plan:
            wh_id = _warehouse_id(wh_name, company)
            if not wh_id:
                continue
            try:
                se = frappe.get_doc(
                    {
                        "doctype": "Stock Entry",
                        "stock_entry_type": "Material Receipt",
                        "company": company,
                        "to_warehouse": wh_id,
                        "items": [
                            {"item_code": code, "qty": qty, "basic_rate": rate, "t_warehouse": wh_id}
                            for code, qty, rate in lines
                        ],
                    }
                )
                se.insert(ignore_permissions=True)
                se.submit()
                created["stock_entries"] += 1
            except Exception:
                frappe.log_error(title="Windseal demo stock seed failed", message=frappe.get_traceback())

    # Seed submitted Sales Invoices across branches + dates for Dashboard trends & ageing.
    if frappe.db.exists("Company", company) and not frappe.db.count("Sales Invoice", {"tally_source": "Windseal Demo"}):
        ref = date.today()
        inv_specs = [
            ("Deccan uPVC Fabricators", "Bachupally Head Office", "WS-RLR-ADJ-120", 50, 420.0, ref - timedelta(days=5), ref + timedelta(days=25), "demo-sinv-001"),
            ("Yelahanka Fenestration Pvt Ltd", "Bengaluru Yelahanka Branch", "SG-TT-GEAR-100", 12, 2150.0, ref - timedelta(days=18), ref - timedelta(days=4), "demo-sinv-002"),
            ("Hooghly Window Works", "Kolkata Hooghly Branch", "WS-WLP-69", 18, 890.0, ref - timedelta(days=45), ref - timedelta(days=15), "demo-sinv-003"),
            ("Charminar Builders & Facades", "LB Nagar Branch", "WS-ESP-SLD-800", 60, 295.0, ref - timedelta(days=75), ref - timedelta(days=45), "demo-sinv-004"),
        ]
        for cust_name, wh_name, item_code, qty, rate, pdate, ddate, guid in inv_specs:
            cust = frappe.db.get_value("Customer", {"customer_name": cust_name}, "name")
            wh_id = _warehouse_id(wh_name, company)
            if not cust or not wh_id:
                continue
            try:
                sinv = frappe.get_doc(
                    {
                        "doctype": "Sales Invoice",
                        "customer": cust,
                        "company": company,
                        "posting_date": pdate.isoformat(),
                        "set_posting_time": 1,
                        "due_date": ddate.isoformat(),
                        "ws_dispatch_branch": wh_id,
                        "ws_warranty_applicable": 1,
                        "tally_guid": guid,
                        "tally_source": "Windseal Demo",
                        "sync_state": "Synced",
                        "items": [{"item_code": item_code, "qty": qty, "rate": rate, "warehouse": wh_id}],
                    }
                )
                sinv.flags.from_tally_adapter = True
                sinv.insert(ignore_permissions=True)
                sinv.submit()
                created["sales_invoices"] += 1
            except Exception:
                frappe.log_error(title="Windseal demo invoice seed failed", message=frappe.get_traceback())

    if frappe.db.exists("Company", company) and not frappe.db.count("Sales Order", {"tally_source": "Windseal Demo"}):
        cust = frappe.db.get_value("Customer", {"customer_name": "Deccan uPVC Fabricators"}, "name")
        wh_id = _warehouse_id("Bachupally Head Office", company)
        if cust and wh_id:
            try:
                so = frappe.get_doc(
                    {
                        "doctype": "Sales Order",
                        "customer": cust,
                        "company": company,
                        "transaction_date": today(),
                        "delivery_date": (date.today() + timedelta(days=7)).isoformat(),
                        "ws_dispatch_branch": wh_id,
                        "tally_source": "Windseal Demo",
                        "items": [{"item_code": "WS-RLR-ADJ-120", "qty": 25, "rate": 420.0, "warehouse": wh_id}],
                    }
                )
                so.insert(ignore_permissions=True)
                created["sales_orders"] += 1
            except Exception:
                frappe.log_error(title="Windseal demo SO seed failed", message=frappe.get_traceback())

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
