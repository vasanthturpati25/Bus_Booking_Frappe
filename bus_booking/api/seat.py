import frappe
from frappe import _

from bus_booking import seat_lock


@frappe.whitelist(allow_guest=True)
def get_available_seats(schedule):
    """Return seat availability for a Schedule, including which seats are
    currently held (temporarily) vs. booked (permanently) — so the frontend
    can grey them out."""
    schedule_doc = frappe.get_doc("Schedule", schedule)
    state = seat_lock.get_seat_state(schedule)

    booked_seat_numbers = [s for s, info in state.items() if info["status"] == "Converted"]
    locked_seat_numbers = [s for s, info in state.items() if info["status"] == "Held"]

    return {
        "success": True,
        "message": "",
        "data": {
            "total_seats": schedule_doc.total_seats,
            "available_seats": schedule_doc.total_seats - len(booked_seat_numbers) - len(locked_seat_numbers),
            "booked_seat_numbers": booked_seat_numbers,
            "locked_seat_numbers": locked_seat_numbers,
        },
    }


@frappe.whitelist(allow_guest=True)
def get_booked_seats(schedule):
    """Return just the confirmed-booked seat numbers for a Schedule (lighter
    call, used when the frontend already knows total/available counts)."""
    state = seat_lock.get_seat_state(schedule)
    booked_seat_numbers = [s for s, info in state.items() if info["status"] == "Converted"]
    return {"success": True, "message": "", "data": booked_seat_numbers}


@frappe.whitelist(allow_guest=True)
def lock_seat(schedule, seat_number, hold_token=None, minutes=None):
    """Temporarily hold a seat for the current caller while checkout is in
    progress. Backed by the Seat Hold doctype (see bus_booking.seat_lock) —
    the mutex is a DB unique constraint, decided by MariaDB, not an
    app-level read-then-write check, so it's safe across concurrent
    requests and multiple app-server workers.

    `hold_token` is only required for anonymous (Guest) callers — a logged
    in Passenger is identified by frappe.session.user."""
    holder = seat_lock.resolve_holder(hold_token)
    kwargs = {}
    if minutes:
        kwargs["minutes"] = int(minutes)

    doc = seat_lock.claim_seat(schedule, seat_number, holder, status="Held", **kwargs)

    return {
        "success": True,
        "message": _("Seat {0} held until {1}.").format(seat_number, doc.expires_at),
        "data": {"seat_number": seat_number, "expires_at": doc.expires_at},
    }


@frappe.whitelist(allow_guest=True)
def release_seat(schedule, seat_number, hold_token=None):
    """Release a previously held seat (e.g. passenger navigated away or
    deselected it)."""
    holder = seat_lock.resolve_holder(hold_token)
    seat_lock.release_seat(schedule, seat_number, holder=holder)

    return {
        "success": True,
        "message": _("Seat {0} released.").format(seat_number),
        "data": {"seat_number": seat_number},
    }
