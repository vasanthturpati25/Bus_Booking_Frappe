import frappe
from frappe.model.document import Document
from frappe.utils import flt


class Payment(Document):
    def validate(self):
        self.validate_amount_matches_booking()
        self.validate_transaction_id()

    def validate_amount_matches_booking(self):
        booking_amount = frappe.db.get_value("Booking", self.booking, "amount")
        if booking_amount is None:
            frappe.throw(f"Could not find Booking {self.booking}.")

        # self.amount can arrive as a string here — whitelisted API args
        # (see bus_booking.api.payment.create_payment) aren't type-cast by
        # Frappe until the doc is actually inserted, which happens *after*
        # this validate() call, not before it.
        if abs(flt(self.amount) - flt(booking_amount)) > 0.01:
            frappe.throw(
                f"Payment amount ({self.amount}) does not match the Booking's "
                f"Final Amount ({booking_amount})."
            )

    def validate_transaction_id(self):
        if self.payment_method != "Cash" and not self.transaction_id:
            frappe.throw(f"Transaction ID is required for {self.payment_method} payments.")

    def before_submit(self):
        """A Payment can only be submitted once its status is resolved
        (not left as Pending) — submitting *is* the act of recording the outcome."""
        if self.payment_status == "Pending":
            frappe.throw(
                "Cannot submit a Payment while status is still Pending. "
                "Set it to Success or Failed first."
            )

    def on_submit(self):
        if self.payment_status == "Success":
            self.update_booking_status("Confirmed")
        elif self.payment_status == "Failed":
            self.update_booking_status("Pending Payment")

    def on_cancel(self):
        """Cancelling a Payment record (e.g. data correction) does not by
        itself cancel the Booking — that's a separate, deliberate action."""
        if self.payment_status == "Success":
            frappe.msgprint(
                "This Payment was Successful and has now been cancelled. "
                "Review the related Booking manually — its status was not changed automatically.",
                alert=True,
                indicator="orange",
            )

    def update_booking_status(self, status):
        booking_doc = frappe.get_doc("Booking", self.booking)
        if booking_doc.docstatus == 1:  # only update submitted bookings
            frappe.db.set_value("Booking", booking_doc.name, "status", status)
