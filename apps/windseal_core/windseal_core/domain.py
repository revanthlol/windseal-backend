"""Windseal Hardware Industries domain constants and idempotent ERPNext bootstrap.

Grounded in https://windsealhardware.com/ (ISO 9001:2015 uPVC & aluminium door/window
hardware manufacturer and authorized distributor for SIEGENIA & Wacker).

Uses stock ERPNext DocTypes (`Warehouse`, `Territory`, `Item Group`, `Customer Group`,
`Brand`, `UOM`) instead of inventing parallel custom tables.
"""

from __future__ import annotations

from typing import Any

COMPANY_NAME = "Windseal Hardware Industries"
DEFAULT_WARRANTY_DAYS = 3650  # 10-year product & powder-coating warranty from invoice date

# Multi-branch operational footprint (Hyderabad HO/Factory/LB Nagar + Bengaluru + Kolkata).
BRANCHES: tuple[dict[str, str], ...] = (
    {
        "warehouse_name": "Bachupally Head Office",
        "city": "Hyderabad",
        "state": "Telangana",
        "pincode": "500090",
        "role": "Head Office",
    },
    {
        "warehouse_name": "Bowrampet Factory",
        "city": "Hyderabad",
        "state": "Telangana",
        "pincode": "500043",
        "role": "Manufacturing",
    },
    {
        "warehouse_name": "LB Nagar Branch",
        "city": "Hyderabad",
        "state": "Telangana",
        "pincode": "500068",
        "role": "Branch & Dispatch",
    },
    {
        "warehouse_name": "Bengaluru Yelahanka Branch",
        "city": "Bengaluru",
        "state": "Karnataka",
        "pincode": "560064",
        "role": "Branch & Dispatch",
    },
    {
        "warehouse_name": "Kolkata Hooghly Branch",
        "city": "Hooghly",
        "state": "West Bengal",
        "pincode": "712234",
        "role": "Branch & Dispatch",
    },
)

# Pan-India sales territories matching Windseal's regional coverage.
REGIONS: tuple[str, ...] = (
    "Telangana",
    "Andhra Pradesh",
    "Karnataka",
    "Tamil Nadu",
    "Kerala",
    "East India",
    "North India",
    "North-East India",
    "North-West India",
)

# Core product categories from windsealhardware.com.
ITEM_GROUPS: tuple[str, ...] = (
    "Sliding Folding Systems",
    "ESPAG & Multipoint Locks",
    "Tilt & Turn Systems",
    "Wonder & Vertical Sliding",
    "Rollers & Wheels",
    "Handles & Locks",
    "Cylinders & Shoot Bolts",
    "Hinges",
    "Gaskets & Wool Pile",
    "Mosquito Mesh & Accessories",
    "Fasteners & Screws",
    "Tools & Portable Machines",
    "Silicone & Sealants",
)

CUSTOMER_GROUPS: tuple[str, ...] = (
    "Fabricator",
    "Dealer",
    "Distributor",
    "Builder / Project",
    "OEM",
    "Retail",
)

BRANDS: tuple[str, ...] = (
    "Windseal",
    "SIEGENIA",
    "Wacker",
)

UOMS: tuple[str, ...] = (
    "Nos",
    "Pair",
    "Set",
    "Meter",
    "Roll",
    "Box",
    "Carton",
    "Kg",
)


def compute_warranty_status(
    invoice_date_iso: str,
    warranty_days: int,
    as_of_iso: str,
) -> dict[str, Any]:
    """Pure warranty eligibility calculator (default 10-year / 3650-day Windseal policy)."""
    from datetime import date, timedelta

    inv_date = date.fromisoformat(invoice_date_iso)
    as_of = date.fromisoformat(as_of_iso)
    days = max(0, int(warranty_days or 0))
    expiry = inv_date + timedelta(days=days)
    remaining = (expiry - as_of).days
    return {
        "invoice_date": inv_date.isoformat(),
        "warranty_days": days,
        "warranty_years": round(days / 365.0, 2),
        "expiry_date": expiry.isoformat(),
        "in_warranty": days > 0 and remaining >= 0,
        "days_remaining": max(0, remaining),
    }


def _ensure_record(doctype: str, name_field: str, value: str, extra: dict[str, Any] | None = None) -> bool:
    import frappe

    if frappe.db.exists(doctype, value):
        return False
    payload = {"doctype": doctype, name_field: value, **(extra or {})}
    frappe.get_doc(payload).insert(ignore_permissions=True)
    return True


def bootstrap_domain(company: str = "") -> dict[str, int]:
    """Idempotently seed Windseal Hardware's standard ERPNext master hierarchy."""
    import frappe

    created = {
        "item_groups": 0,
        "customer_groups": 0,
        "territories": 0,
        "brands": 0,
        "uoms": 0,
        "warehouses": 0,
    }

    for ig in ITEM_GROUPS:
        if _ensure_record("Item Group", "item_group_name", ig, {"parent_item_group": "All Item Groups"}):
            created["item_groups"] += 1

    for cg in CUSTOMER_GROUPS:
        if _ensure_record("Customer Group", "customer_group_name", cg, {"parent_customer_group": "All Customer Groups"}):
            created["customer_groups"] += 1

    for region in REGIONS:
        if _ensure_record("Territory", "territory_name", region, {"parent_territory": "All Territories"}):
            created["territories"] += 1

    for brand in BRANDS:
        if _ensure_record("Brand", "brand", brand):
            created["brands"] += 1

    for uom in UOMS:
        if _ensure_record("UOM", "uom_name", uom):
            created["uoms"] += 1

    resolved_company = company or frappe.defaults.get_global_default("company")
    if resolved_company and frappe.db.exists("Company", resolved_company):
        for branch in BRANCHES:
            wname = branch["warehouse_name"]
            if not frappe.db.exists("Warehouse", {"warehouse_name": wname, "company": resolved_company}):
                frappe.get_doc(
                    {
                        "doctype": "Warehouse",
                        "warehouse_name": wname,
                        "company": resolved_company,
                        "city": branch["city"],
                        "state": branch["state"],
                        "pin": branch["pincode"],
                    }
                ).insert(ignore_permissions=True)
                created["warehouses"] += 1

    return created
