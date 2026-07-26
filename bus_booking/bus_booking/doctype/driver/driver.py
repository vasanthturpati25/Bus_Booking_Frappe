import frappe
from frappe.model.document import Document
from frappe.utils import getdate, today


class Driver(Document):
    def validate(self):
        self.validate_license_expiry()
        self.validate_experience()

    def validate_license_expiry(self):
        """License must not already be expired when the record is saved as Active."""
        if self.license_expiry_date and getdate(self.license_expiry_date) < getdate(today()):
            if self.status == "Active":
                frappe.throw(
                    f"License for {self.driver_name} expired on {self.license_expiry_date}. "
                    f"This driver cannot be marked Active."
                )
            frappe.msgprint(
                f"Warning: License for {self.driver_name} has expired.", alert=True, indicator="orange"
            )

    def validate_experience(self):
        if self.experience_years is not None and self.experience_years < 0:
            frappe.throw("Experience (years) cannot be negative.")

    def is_eligible_for_schedule(self, travel_date):
        """Helper used by Schedule (Phase 2) to check driver eligibility on assignment."""
        if self.status != "Active":
            return False
        if getdate(self.license_expiry_date) < getdate(travel_date):
            return False
        return True
