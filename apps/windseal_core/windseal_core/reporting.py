"""Deep Branch & Reporting module consolidating branch profiles, ageing, trends, and KPIs."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from windseal_core.domain import BRANCHES

AGE_BUCKETS: tuple[str, ...] = ("0-30 Days", "31-60 Days", "61-90 Days", ">90 Days")


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-") or "branch"


def get_live_branches() -> list[dict[str, Any]]:
    """Return live Windseal Warehouse branches merged with domain defaults."""
    import frappe

    rows = frappe.get_all(
        "Warehouse",
        filters={"ws_is_windseal_branch": 1, "disabled": 0},
        fields=[
            "name",
            "warehouse_name",
            "city",
            "state",
            "pin",
            "ws_branch_role",
            "ws_branch_manager",
            "ws_branch_phone",
            "ws_branch_address",
        ],
        order_by="creation asc",
    )
    if not rows:
        fallback_by_name = {b["warehouse_name"]: b for b in BRANCHES}
        all_warehouses = frappe.get_all(
            "Warehouse",
            filters={"warehouse_name": ["in", list(fallback_by_name.keys())], "disabled": 0},
            fields=["name", "warehouse_name", "city", "state", "pin"],
        )
        if all_warehouses:
            rows = [
                {
                    **w,
                    "ws_branch_role": fallback_by_name.get(w["warehouse_name"], {}).get("role", "Branch & Dispatch"),
                    "ws_branch_manager": fallback_by_name.get(w["warehouse_name"], {}).get("manager", ""),
                    "ws_branch_phone": fallback_by_name.get(w["warehouse_name"], {}).get("phone", ""),
                    "ws_branch_address": fallback_by_name.get(w["warehouse_name"], {}).get("address", ""),
                }
                for w in all_warehouses
            ]
        else:
            return [
                {
                    "name": b["warehouse_name"],
                    "slug": _slugify(b["warehouse_name"]),
                    "warehouse_name": b["warehouse_name"],
                    "city": b["city"],
                    "state": b["state"],
                    "pincode": b["pincode"],
                    "role": b["role"],
                    "manager": b["manager"],
                    "phone": b["phone"],
                    "address": b["address"],
                }
                for b in BRANCHES
            ]

    return [
        {
            "name": r["name"],
            "slug": _slugify(r.get("warehouse_name") or r["name"]),
            "warehouse_name": r.get("warehouse_name") or r["name"],
            "city": r.get("city") or "",
            "state": r.get("state") or "",
            "pincode": r.get("pin") or "",
            "role": r.get("ws_branch_role") or "Branch & Dispatch",
            "manager": r.get("ws_branch_manager") or "",
            "phone": r.get("ws_branch_phone") or "",
            "address": r.get("ws_branch_address") or "",
        }
        for r in rows
    ]


def compute_ageing_buckets(
    invoices: list[dict[str, Any]],
    *,
    as_of: str | None = None,
) -> list[dict[str, Any]]:
    """Classify outstanding receivables into 0-30, 31-60, 61-90, and >90 day buckets."""
    ref = date.fromisoformat(as_of) if as_of else date.today()
    totals: dict[str, dict[str, Any]] = {b: {"bucket": b, "amount": 0.0, "count": 0} for b in AGE_BUCKETS}

    for inv in invoices:
        outstanding = float(inv.get("outstanding_amount") or 0.0)
        if outstanding <= 0:
            continue
        raw_date = str(inv.get("due_date") or inv.get("posting_date") or "")[:10]
        if not raw_date:
            bucket = "0-30 Days"
        else:
            try:
                age = max(0, (ref - date.fromisoformat(raw_date)).days)
            except ValueError:
                age = 0
            if age <= 30:
                bucket = "0-30 Days"
            elif age <= 60:
                bucket = "31-60 Days"
            elif age <= 90:
                bucket = "61-90 Days"
            else:
                bucket = ">90 Days"
        totals[bucket]["amount"] = round(totals[bucket]["amount"] + outstanding, 2)
        totals[bucket]["count"] += 1

    return [totals[b] for b in AGE_BUCKETS]


def compute_sales_trend(
    invoices: list[dict[str, Any]],
    *,
    days: int = 30,
    as_of: str | None = None,
) -> list[dict[str, Any]]:
    """Aggregate invoice totals by posting date over the trailing window."""
    ref = date.fromisoformat(as_of) if as_of else date.today()
    cutoff = (ref - timedelta(days=max(1, int(days)))).isoformat()
    by_day: dict[str, dict[str, Any]] = {}
    for inv in invoices:
        pdate = str(inv.get("posting_date") or "")[:10]
        if not pdate or pdate < cutoff:
            continue
        entry = by_day.setdefault(pdate, {"date": pdate, "amount": 0.0, "count": 0})
        entry["amount"] = round(entry["amount"] + float(inv.get("grand_total") or 0.0), 2)
        entry["count"] += 1
    return [by_day[k] for k in sorted(by_day)]


def compute_business_overview(branch: str | None = None, days: int = 30) -> dict[str, Any]:
    """Single-call KPI, ageing, trend, and branch/category breakdown for Dashboard & Reports."""
    import frappe

    branch_clause = " AND ws_dispatch_branch = %s" if branch else ""
    branch_params: tuple[Any, ...] = (branch,) if branch else ()

    def _scalar(query: str, params: tuple[Any, ...] = ()) -> float:
        res = frappe.db.sql(query, params, as_dict=True)
        return float((res[0].get("val") if res else 0.0) or 0.0)

    revenue_total = _scalar(
        f"SELECT SUM(grand_total) AS val FROM `tabSales Invoice` WHERE docstatus = 1 AND tally_soft_deleted = 0{branch_clause}",
        branch_params,
    )
    receivables_outstanding = _scalar(
        f"SELECT SUM(outstanding_amount) AS val FROM `tabSales Invoice` WHERE docstatus = 1 AND tally_soft_deleted = 0{branch_clause}",
        branch_params,
    )
    payables_outstanding = _scalar(
        "SELECT SUM(outstanding_amount) AS val FROM `tabPurchase Invoice` WHERE docstatus = 1 AND tally_soft_deleted = 0"
    )
    overdue_amount = _scalar(
        f"""
        SELECT SUM(outstanding_amount) AS val
        FROM `tabSales Invoice`
        WHERE docstatus = 1 AND tally_soft_deleted = 0
          AND outstanding_amount > 0 AND due_date < CURDATE(){branch_clause}
        """,
        branch_params,
    )

    so_filters: dict[str, Any] = {"status": ["not in", ["Completed", "Cancelled", "Closed"]]}
    lead_filters: dict[str, Any] = {"status": ["in", ["Lead", "Open", "Replied", "Opportunity"]]}
    bin_filters: dict[str, Any] = {"actual_qty": ["<=", 10]}
    if branch:
        so_filters["ws_dispatch_branch"] = branch
        lead_filters["ws_preferred_branch"] = branch
        bin_filters["warehouse"] = branch

    inv_rows = frappe.db.sql(
        f"""
        SELECT name, customer, ws_dispatch_branch, posting_date, due_date, grand_total, outstanding_amount
        FROM `tabSales Invoice`
        WHERE docstatus = 1 AND tally_soft_deleted = 0{branch_clause}
        ORDER BY posting_date desc
        LIMIT 500
        """,
        branch_params,
        as_dict=True,
    )

    branches = get_live_branches()
    inv_by_branch = frappe.db.sql(
        """
        SELECT ws_dispatch_branch AS warehouse,
               COUNT(*) AS orders,
               COALESCE(SUM(grand_total), 0) AS revenue,
               COALESCE(SUM(outstanding_amount), 0) AS outstanding
        FROM `tabSales Invoice`
        WHERE docstatus = 1 AND tally_soft_deleted = 0
        GROUP BY ws_dispatch_branch
        """,
        as_dict=True,
    )
    inv_map = {r["warehouse"]: r for r in (inv_by_branch or [])}

    stock_by_branch = frappe.db.sql(
        """
        SELECT warehouse, COALESCE(SUM(actual_qty * valuation_rate), 0) AS stock_value
        FROM `tabBin`
        GROUP BY warehouse
        """,
        as_dict=True,
    )
    stock_map = {r["warehouse"]: float(r["stock_value"] or 0.0) for r in (stock_by_branch or [])}

    cat_rows = frappe.db.sql(
        f"""
        SELECT i.item_group AS category, COALESCE(SUM(b.actual_qty * b.valuation_rate), 0) AS value
        FROM `tabBin` b
        INNER JOIN `tabItem` i ON i.name = b.item_code
        {"WHERE b.warehouse = %s" if branch else ""}
        GROUP BY i.item_group
        ORDER BY value DESC
        """,
        branch_params,
        as_dict=True,
    )

    branch_summary: list[dict[str, Any]] = []
    for b in branches:
        wh = b["name"]
        inv_b = inv_map.get(wh, {})
        branch_summary.append(
            {
                "warehouse": wh,
                "slug": b["slug"],
                "warehouse_name": b["warehouse_name"],
                "city": b["city"],
                "manager": b["manager"],
                "orders": int(inv_b.get("orders") or 0),
                "revenue": round(float(inv_b.get("revenue") or 0.0), 2),
                "outstanding": round(float(inv_b.get("outstanding") or 0.0), 2),
                "stock_value": round(stock_map.get(wh, 0.0), 2),
                "employees": int(frappe.db.count("Windseal Branch Staff", {"branch": wh}))
                if frappe.db.exists("DocType", "Windseal Branch Staff")
                else 0,
                "customers": int(frappe.db.count("Customer", {"ws_preferred_branch": wh, "tally_soft_deleted": 0})),
            }
        )

    return {
        "branch": branch,
        "revenue_total": round(revenue_total, 2),
        "receivables_outstanding": round(receivables_outstanding, 2),
        "payables_outstanding": round(payables_outstanding, 2),
        "overdue_amount": round(overdue_amount, 2),
        "open_sales_orders": int(frappe.db.count("Sales Order", so_filters)),
        "open_leads": int(frappe.db.count("Lead", lead_filters)),
        "active_skus": int(frappe.db.count("Item", {"disabled": 0, "tally_soft_deleted": 0})),
        "low_stock_bins": int(frappe.db.count("Bin", bin_filters)),
        "ageing_buckets": compute_ageing_buckets(inv_rows or []),
        "sales_trend": compute_sales_trend(inv_rows or [], days=days),
        "branch_summary": branch_summary,
        "category_stock_value": [
            {"category": r["category"] or "Uncategorized", "value": round(float(r["value"] or 0.0), 2)}
            for r in (cat_rows or [])
        ],
    }
