import json

import frappe
from frappe.model.document import Document


class WindsealTallyMapping(Document):
    def validate(self) -> None:
        if self.transform_config_json:
            try:
                parsed = json.loads(self.transform_config_json)
            except json.JSONDecodeError as exc:
                frappe.throw(f"Invalid transform_config_json: {exc}")
            if not isinstance(parsed, dict):
                frappe.throw("transform_config_json must be a JSON object.")

        if not self.tally_company:
            self.tally_company = "*"
