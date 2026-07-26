import re

import frappe
from frappe.model.document import Document
from frappe.utils import getdate, today


class Passenger(Document):
    def validate(self):
        self.validate_phone()
        self.validate_email()
        self.validate_dob()
        self.set_full_name()
        self.reset_verification_on_phone_change()

    def reset_verification_on_phone_change(self):
        if self.is_new():
            return
        previous_phone = frappe.db.get_value("Passenger", self.name, "phone")
        if previous_phone and previous_phone != self.phone:
            self.phone_verified = 0

    def validate_phone(self):
        digits_only = "".join(ch for ch in self.phone if ch.isdigit())
        if len(digits_only) < 10:
            frappe.throw("Phone number must have at least 10 digits.")

    def validate_email(self):
        if self.email:
            pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
            if not re.match(pattern, self.email):
                frappe.throw(f"'{self.email}' is not a valid email address.")

    def validate_dob(self):
        if self.dob and getdate(self.dob) > getdate(today()):
            frappe.throw("Date of Birth cannot be in the future.")

    def set_full_name(self):
        parts = [self.first_name, self.last_name]
        self.full_name = " ".join(p for p in parts if p)

    def get_age(self):
        if not self.dob:
            return None
        dob = getdate(self.dob)
        current = getdate(today())
        age = current.year - dob.year
        if (current.month, current.day) < (dob.month, dob.day):
            age -= 1
        return age
