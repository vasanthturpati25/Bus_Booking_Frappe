import frappe
from frappe.model.document import Document


class Conductor(Document):
    def validate(self):
        self.validate_phone()

    def validate_phone(self):
        digits_only = "".join(ch for ch in self.phone if ch.isdigit())
        if len(digits_only) < 10:
            frappe.throw("Phone number must have at least 10 digits.")

    def is_eligible_for_schedule(self):
        """Helper used by Schedule (Phase 2) to check conductor eligibility on assignment."""
        return self.status == "Active"
