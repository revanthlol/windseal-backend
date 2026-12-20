import frappe
from frappe.model.document import Document


class WindsealSyncSettings(Document):
    def validate(self) -> None:
        if self.poll_interval_seconds is not None and self.poll_interval_seconds < 5:
            frappe.throw("Poll interval must be at least 5 seconds to avoid blocking Tally.")
        if self.reconcile_tolerance is not None and self.reconcile_tolerance < 0:
            frappe.throw("Reconcile variance tolerance cannot be negative.")

        seen = set()
        for row in self.get("ownership_rules") or []:
            if row.entity_type in seen:
                frappe.throw(f"Duplicate ownership rule for entity type: {row.entity_type}")
            seen.add(row.entity_type)

    def get_owner_for(self, entity_type: str) -> str:
        """Return 'Tally' or 'ERPNext' for the given DocType."""
        for row in self.get("ownership_rules") or []:
            if row.entity_type == entity_type:
                return row.owner_system or "ERPNext"
        return "ERPNext"
