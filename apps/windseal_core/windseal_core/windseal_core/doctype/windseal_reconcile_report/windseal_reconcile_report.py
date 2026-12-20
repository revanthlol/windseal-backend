import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class WindsealReconcileReport(Document):
    def validate(self) -> None:
        tolerance = float(self.tolerance if self.tolerance is not None else 1.0)
        total_abs = 0.0
        drift_count = 0

        for line in self.get("lines") or []:
            tally_amt = float(line.tally_amount or 0.0)
            erp_amt = float(line.erp_amount or 0.0)
            variance = round(erp_amt - tally_amt, 4)
            line.variance = variance
            if line.status not in ("Missing in ERP", "Missing in Tally"):
                line.status = "Matched" if abs(variance) <= tolerance else "Drift"
            total_abs += abs(variance)
            if line.status != "Matched":
                drift_count += 1

        self.total_variance = round(total_abs, 4)
        self.drift_line_count = drift_count

        if self.accountant_signoff:
            self.overall_status = "Signed Off"
            if not self.signed_off_by:
                self.signed_off_by = frappe.session.user
            if not self.signed_off_at:
                self.signed_off_at = now_datetime()
        else:
            self.overall_status = "Drift Detected" if drift_count > 0 else "Matched"
            self.signed_off_by = None
            self.signed_off_at = None
