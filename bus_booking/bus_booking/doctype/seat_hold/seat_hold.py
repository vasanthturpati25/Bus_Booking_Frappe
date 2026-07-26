import frappe
from frappe.model.document import Document


class SeatHold(Document):
    def validate(self):
        self.schedule_seat = f"{self.schedule}|{self.seat_number}"

        if self.status == "Held" and not self.expires_at:
            frappe.throw("A Held Seat Hold must have an Expires At value.")
