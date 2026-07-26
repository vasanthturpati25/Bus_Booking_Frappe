import frappe
from frappe.model.document import Document


class PhoneOTP(Document):
    def validate(self):
        if self.verified and not self.verified_at:
            self.verified_at = frappe.utils.now_datetime()
