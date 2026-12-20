import frappe
from frappe.model.document import Document


class WindsealTallyOutbox(Document):
    def validate(self) -> None:
        if self.max_attempts is not None and self.max_attempts < 1:
            frappe.throw("max_attempts must be at least 1.")
        if self.attempts is not None and self.attempts < 0:
            frappe.throw("attempts cannot be negative.")
