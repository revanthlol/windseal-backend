"""Pure reconciliation & GUID-deletion diff helpers."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def compute_guid_deletions(
    erp_guids: Iterable[str],
    tally_guids: Iterable[str],
) -> list[str]:
    """Return GUIDs present in ERPNext that vanished from Tally."""
    tally_set = {g for g in tally_guids if g}
    return sorted(g for g in set(erp_guids) if g and g not in tally_set)


def reconcile_snapshots(
    tally_rows: list[dict[str, Any]],
    erp_rows: list[dict[str, Any]],
    *,
    tolerance: float = 1.0,
) -> dict[str, Any]:
    """Compare Tally and ERPNext aggregate rows by `(category, reference_key)`.

    Each row must have `category`, `reference_key`, `amount`, and optionally `reference_label`.
    """
    tally_map: dict[tuple[str, str], dict[str, Any]] = {}
    for row in tally_rows:
        key = (str(row["category"]), str(row["reference_key"]))
        tally_map[key] = row

    erp_map: dict[tuple[str, str], dict[str, Any]] = {}
    for row in erp_rows:
        key = (str(row["category"]), str(row["reference_key"]))
        erp_map[key] = row

    all_keys = sorted(set(tally_map) | set(erp_map))
    lines: list[dict[str, Any]] = []
    total_abs_variance = 0.0
    drift_count = 0

    for category, ref_key in all_keys:
        t_row = tally_map.get((category, ref_key))
        e_row = erp_map.get((category, ref_key))
        t_amt = float(t_row["amount"]) if t_row else 0.0
        e_amt = float(e_row["amount"]) if e_row else 0.0
        label = (t_row or e_row or {}).get("reference_label") or ref_key
        variance = round(e_amt - t_amt, 4)

        if t_row is None:
            status = "Missing in Tally"
        elif e_row is None:
            status = "Missing in ERP"
        elif abs(variance) <= tolerance:
            status = "Matched"
        else:
            status = "Drift"

        total_abs_variance += abs(variance)
        if status != "Matched":
            drift_count += 1

        lines.append(
            {
                "category": category,
                "reference_key": ref_key,
                "reference_label": label,
                "tally_amount": t_amt,
                "erp_amount": e_amt,
                "variance": variance,
                "status": status,
            }
        )

    return {
        "overall_status": "Drift Detected" if drift_count > 0 else "Matched",
        "tolerance": tolerance,
        "total_variance": round(total_abs_variance, 4),
        "drift_line_count": drift_count,
        "lines": lines,
    }
