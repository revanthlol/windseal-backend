"""Ownership enforcement helpers (Tally vs ERPNext during staged cutover)."""

from __future__ import annotations

CONTROLLED_ENTITIES = (
    "Customer",
    "Supplier",
    "Item",
    "Sales Invoice",
    "Purchase Invoice",
    "Payment Entry",
    "Journal Entry",
    "Quotation",
    "Sales Order",
)


def is_write_allowed(
    entity_type: str,
    owner_system: str,
    *,
    is_from_adapter: bool = False,
) -> tuple[bool, str]:
    """Pure decision helper: return `(allowed, reason)`."""
    if entity_type not in CONTROLLED_ENTITIES:
        return True, "uncontrolled"
    if owner_system == "Tally" and not is_from_adapter:
        return (
            False,
            f"{entity_type} is currently owned by Tally. Edit it in Tally or flip ownership after cutover.",
        )
    if owner_system == "ERPNext" and is_from_adapter:
        return (
            False,
            f"{entity_type} is already owned by ERPNext. Tally ingest blocked for this entity.",
        )
    return True, "ok"


def get_entity_owner(entity_type: str) -> str:
    """Read current owner system for `entity_type` from Windseal Sync Settings."""
    import frappe

    if not frappe.db.exists("DocType", "Windseal Sync Settings"):
        return "ERPNext"
    settings = frappe.get_single("Windseal Sync Settings")
    return settings.get_owner_for(entity_type)


def assert_write_allowed(entity_type: str, *, is_from_adapter: bool = False) -> None:
    """Throw ValidationError if current ownership prohibits the write."""
    import frappe

    owner = get_entity_owner(entity_type)
    allowed, reason = is_write_allowed(entity_type, owner, is_from_adapter=is_from_adapter)
    if not allowed:
        frappe.throw(reason, frappe.PermissionError)
