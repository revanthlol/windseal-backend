import frappe
from frappe.model.document import Document

NON_NEGATIVE_FIELDS = (
    "total_records",
    "created_count",
    "updated_count",
    "skipped_count",
    "deleted_count",
    "failed_count",
)


class WindsealSyncBatch(Document):
    def validate(self) -> None:
        for field in NON_NEGATIVE_FIELDS:
            if (getattr(self, field, 0) or 0) < 0:
                frappe.throw(f"{field} cannot be negative.")
        if (
            self.from_alter_id
            and self.to_alter_id
            and self.to_alter_id < self.from_alter_id
        ):
            frappe.throw("to_alter_id cannot be less than from_alter_id.")
