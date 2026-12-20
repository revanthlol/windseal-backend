"""Post-install bootstrap for Windseal Core."""

from __future__ import annotations

DEFAULT_ENTITY_OWNERSHIP = [
    ("Customer", "Tally"),
    ("Supplier", "Tally"),
    ("Item", "Tally"),
    ("Sales Invoice", "Tally"),
    ("Purchase Invoice", "Tally"),
    ("Payment Entry", "Tally"),
    ("Journal Entry", "Tally"),
    ("Quotation", "ERPNext"),
    ("Sales Order", "ERPNext"),
]


def after_install() -> None:
    """Seed default Windseal Sync Settings rows on fresh site install."""
    import frappe

    settings = frappe.get_single("Windseal Sync Settings")
    if not settings.get("ownership_rules"):
        for entity_type, owner in DEFAULT_ENTITY_OWNERSHIP:
            settings.append(
                "ownership_rules",
                {
                    "entity_type": entity_type,
                    "owner_system": owner,
                    "notes": "Seeded default (Mirror phase — flip per module during cutover).",
                },
            )
    if not settings.sync_phase:
        settings.sync_phase = "Mirror"
    if not settings.poll_interval_seconds:
        settings.poll_interval_seconds = 15
    if not settings.reconcile_tolerance:
        settings.reconcile_tolerance = 1.0
    settings.save(ignore_permissions=True)

    # Seed Windseal Hardware's standard ERPNext categories, regions, brands, UOMs, and branches.
    from windseal_core.domain import bootstrap_domain

    bootstrap_domain()
