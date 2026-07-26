import io

import frappe
import qrcode
from frappe.model.document import Document
from frappe.utils.file_manager import save_file


class Ticket(Document):
    def validate(self):
        self.validate_booking_is_confirmed()

    def validate_booking_is_confirmed(self):
        booking_status = frappe.db.get_value("Booking", self.booking, "status")
        if booking_status not in ("Confirmed", "Completed"):
            frappe.throw(
                f"Cannot issue a Ticket for Booking {self.booking} — "
                f"its status is '{booking_status}', not Confirmed."
            )

    def after_insert(self):
        if not self.qr_code:
            self.generate_qr_code()
            self.db_set("qr_code", self.qr_code, update_modified=False)

    def generate_qr_code(self):
        """Encode the Booking reference into a QR image and attach it to this Ticket."""
        qr = qrcode.QRCode(version=1, box_size=8, border=2)
        qr.add_data(f"BOOKING:{self.booking}")
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)

        file_doc = save_file(
            fname=f"{self.booking}_qr.png",
            content=buffer.getvalue(),
            dt=self.doctype,
            dn=self.name,
            is_private=1,
        )
        self.qr_code = file_doc.file_url

    def on_trash(self):
        if self.ticket_status == "Issued":
            frappe.throw(
                "Cannot delete an Issued Ticket. Cancel it first by setting "
                "Ticket Status to Cancelled."
            )
