import frappe
from frappe.model.document import Document

from bus_booking import seat_lock

GST_RATE = 0.05  # 5% — adjust per actual tax requirement


class Booking(Document):
    def validate(self):
        self.validate_seats_not_empty()
        self.validate_no_duplicate_seat_numbers()
        self.calculate_amounts()

    def validate_seats_not_empty(self):
        if not self.seats:
            frappe.throw("A Booking must have at least one seat.")

    def validate_no_duplicate_seat_numbers(self):
        seen = set()
        for row in self.seats:
            if row.seat_number in seen:
                frappe.throw(f"Row {row.idx}: Seat {row.seat_number} is listed more than once.")
            seen.add(row.seat_number)

    def calculate_amounts(self):
        """Fare Total = sum of active seat fares.
        GST = percentage of Fare Total.
        Final Amount = Fare Total + GST - Discount."""
        active_seats = [row for row in self.seats if row.status != "Cancelled"]
        self.fare_total = sum(row.fare for row in active_seats)

        if self.discount_amount is None:
            self.discount_amount = 0

        self.gst_amount = round(self.fare_total * GST_RATE, 2)
        self.amount = self.fare_total + self.gst_amount - self.discount_amount

        if self.amount < 0:
            frappe.throw("Final Amount cannot be negative — check the discount applied.")

    def before_submit(self):
        """Reserve seats on the linked Schedule.

        This is the one choke point every path to Confirmed goes through —
        the API's create_booking + confirm_booking, and a desk user
        submitting a Booking directly. Each seat is claimed via
        bus_booking.seat_lock (a DB unique-constraint mutex — this is what
        actually stops two Bookings from confirming the same seat; the
        create_booking API's hold check is only a fail-fast UX nicety, not
        the real guard). Seats are claimed in seat_number order so that two
        Bookings racing over overlapping seat sets always acquire their
        Seat Hold row locks in the same order, avoiding lock-order deadlocks.
        Everything here runs inside this request's single DB transaction, so
        a failure on any seat aborts the whole submit — nothing partially
        commits."""
        holder = self.hold_token or f"operator:{frappe.session.user}"

        active_rows = [row for row in self.seats if row.status != "Cancelled"]
        for row in sorted(active_rows, key=lambda r: r.seat_number):
            seat_lock.claim_seat(self.schedule, row.seat_number, holder, status="Converted", booking=self.name)

        schedule_doc = frappe.get_doc("Schedule", self.schedule)
        schedule_doc.increase_booked_seats(len(active_rows))
        self.status = "Confirmed"

    def before_cancel(self):
        """Cancel any submitted Payment and close an Issued Ticket linked to this
        Booking first — Frappe refuses to cancel a document that still has other
        submitted documents linked to it. Runs before that check regardless of
        whether cancel was triggered from the desk UI or the API."""
        self._cancel_linked_payments()
        self._cancel_linked_ticket()

    def _cancel_linked_payments(self):
        for payment_name in frappe.get_all(
            "Payment", filters={"booking": self.name, "docstatus": 1}, pluck="name"
        ):
            payment = frappe.get_doc("Payment", payment_name)
            payment.flags.ignore_permissions = True
            payment.cancel()

    def _cancel_linked_ticket(self):
        ticket_name = frappe.db.exists("Ticket", {"booking": self.name, "ticket_status": "Issued"})
        if ticket_name:
            ticket = frappe.get_doc("Ticket", ticket_name)
            ticket.ticket_status = "Cancelled"
            ticket.flags.ignore_permissions = True
            ticket.save()

    def on_cancel(self):
        """Release the reserved seats back to the Schedule, both the
        aggregate count and the individual Seat Hold rows (so the seats
        show up as free again in the seat map, not just in the count)."""
        schedule_doc = frappe.get_doc("Schedule", self.schedule)
        active_seat_count = len([row for row in self.seats if row.status != "Cancelled"])
        schedule_doc.decrease_booked_seats(active_seat_count)
        seat_lock.release_booking_seats(self.name)
        self.status = "Cancelled"

    def on_update_after_submit(self):
        """Allow status to progress to Completed after travel, without
        reopening seat/fare fields (those stay locked once submitted)."""
        if self.status not in ("Confirmed", "Cancelled", "Completed"):
            frappe.throw("Invalid status transition for a submitted Booking.")
