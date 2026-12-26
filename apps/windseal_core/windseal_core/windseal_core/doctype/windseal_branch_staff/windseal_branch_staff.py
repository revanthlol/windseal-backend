import frappe
from frappe.model.document import Document


class WindsealBranchStaff(Document):
    def validate(self) -> None:
        if self.email:
            self.email = self.email.strip().lower()
        if self.full_name:
            self.full_name = self.full_name.strip()
