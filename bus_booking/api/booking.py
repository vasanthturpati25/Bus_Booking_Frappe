import frappe
from frappe import _

from bus_booking import seat_lock


@frappe.whitelist()
def create_booking(passenger, schedule, seats, hold_token=None):
    """Create a new Booking (Draft) for the given Schedule.

    Args:
        passenger (str): Passenger docname.
        schedule (str): Schedule docname.
        seats (list[dict] | str): List of seat rows, e.g.
            [{"seat_number": "A1", "passenger_name": "John", "fare": 1000}, ...]
            Accepts a JSON string too, since some HTTP clients send it that way.
        hold_token (str): Accepted for forward-compatibility with a future
            guest checkout flow, but this endpoint still requires login today
            (see bus_booking.seat_lock.resolve_holder — a logged-in caller is
            identified by frappe.session.user regardless of hold_token, and
            Guest booking is gated on an OTP-based passenger flow that
            doesn't exist yet, so allowing Guest here would let a caller
            attach a booking to an arbitrary Passenger record).
            Every seat listed must currently be held (via api.seat.lock_seat)
            by this same caller; this is a fail-fast UX check, not the real
            guard — the real guard is Booking.before_submit re-checking each
            hold under a row lock, so this check alone being racy is not a
            correctness issue.

    Returns:
        dict: {success, message, data: {name, fare_total, gst_amount, amount}}
    """
    seats = frappe.parse_json(seats) if isinstance(seats, str) else seats

    if not seats:
        frappe.throw(_("At least one seat is required to create a booking."))

    if not frappe.db.get_value("Passenger", passenger, "phone_verified"):
        frappe.throw(_("Please verify your phone number before booking."), frappe.ValidationError)

    holder = seat_lock.resolve_holder(hold_token)
    state = seat_lock.get_seat_state(schedule)
    for row in seats:
        seat_info = state.get(row["seat_number"])
        if not seat_info or seat_info["status"] != "Held" or seat_info["held_by"] != holder:
            frappe.throw(_("Seat {0} is not held by you. Please select it again.").format(row["seat_number"]))

    booking = frappe.get_doc(
        {
            "doctype": "Booking",
            "passenger": passenger,
            "schedule": schedule,
            "seats": seats,
            "hold_token": holder,
        }
    )
    booking.insert()

    return {
        "success": True,
        "message": _("Booking created successfully."),
        "data": {
            "name": booking.name,
            "status": booking.status,
            "fare_total": booking.fare_total,
            "gst_amount": booking.gst_amount,
            "discount_amount": booking.discount_amount,
            "amount": booking.amount,
        },
    }


@frappe.whitelist()
def confirm_booking(name):
    """Submit a Draft Booking, reserving its seats on the Schedule."""
    booking = frappe.get_doc("Booking", name)

    if booking.docstatus != 0:
        frappe.throw(_("Only Draft bookings can be confirmed."))

    booking.submit()

    return {
        "success": True,
        "message": _("Booking confirmed."),
        "data": {"name": booking.name, "status": booking.status},
    }


@frappe.whitelist()
def cancel_booking(name, reason=None):
    """Cancel a submitted Booking, releasing its seats back to the Schedule.

    Booking.before_cancel() handles cancelling any linked Payment/Ticket
    first, so this works the same way regardless of entry point (here or
    the desk's native Cancel button)."""
    booking = frappe.get_doc("Booking", name)

    if booking.docstatus != 1:
        frappe.throw(_("Only Confirmed bookings can be cancelled."))

    if reason:
        booking.add_comment("Comment", text=f"Cancellation reason: {reason}")

    booking.cancel()

    return {
        "success": True,
        "message": _("Booking cancelled."),
        "data": {"name": booking.name, "status": booking.status},
    }


@frappe.whitelist()
def get_booking(name):
    """Fetch a single Booking with its seats, for a confirmation/details screen."""
    booking = frappe.get_doc("Booking", name)
    frappe.has_permission("Booking", doc=booking, throw=True)

    return {
        "success": True,
        "message": "",
        "data": {
            "name": booking.name,
            "passenger": booking.passenger,
            "schedule": booking.schedule,
            "booking_date": booking.booking_date,
            "status": booking.status,
            "fare_total": booking.fare_total,
            "gst_amount": booking.gst_amount,
            "discount_amount": booking.discount_amount,
            "amount": booking.amount,
            "seats": [
                {
                    "seat_number": row.seat_number,
                    "passenger_name": row.passenger_name,
                    "fare": row.fare,
                    "status": row.status,
                }
                for row in booking.seats
            ],
        },
    }


@frappe.whitelist()
def get_booking_history(passenger=None):
    """List bookings for the given passenger (defaults to the linked
    Passenger of the currently logged-in user, if one exists)."""
    if not passenger:
        passenger = frappe.db.get_value(
            "Passenger", {"linked_user": frappe.session.user}, "name"
        )

    if not passenger:
        return {"success": True, "message": "", "data": []}

    bookings = frappe.get_list(
        "Booking",
        filters={"passenger": passenger},
        fields=["name", "schedule", "booking_date", "status", "amount"],
        order_by="booking_date desc",
    )

    return {"success": True, "message": "", "data": bookings}
