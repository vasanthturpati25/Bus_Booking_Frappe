"""Seat-hold locking engine.

This is the single place that decides who is allowed to occupy a
(schedule, seat_number) slot. Both the whitelisted API (bus_booking.api.seat)
and the Booking doctype controller (on submit) call into this module rather
than duplicating the locking logic.

The mutex is the DB-level unique index on Seat Hold.schedule_seat, not a
Python-level check. A concurrent INSERT racing for the same seat is decided
by MariaDB, not by the order in which two app-server threads happen to read
a value — that's what makes this safe across multiple gunicorn workers.
"""

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime, now_datetime

DEFAULT_HOLD_MINUTES = 5


def resolve_holder(hold_token=None):
    """Turn the current request into a holder token.

    frappe.session.sid is NOT usable here: Frappe deliberately sets
    sid = "Guest" (a literal, shared string) for every unauthenticated
    visitor (see Session.start() in frappe/sessions.py) rather than a
    per-browser value, so it can't distinguish two different guests. Since
    this app is guest-first, anonymous callers must instead supply their own
    `hold_token` — a random id the frontend mints once per booking session
    (e.g. crypto.randomUUID(), kept in sessionStorage) and sends on every
    hold_seat / release_seat / create_booking call.
    """
    if frappe.session.user != "Guest":
        return f"user:{frappe.session.user}"

    if not hold_token:
        frappe.throw(_("hold_token is required to hold or book a seat as a guest."))

    return f"guest:{hold_token}"


def claim_seat(schedule, seat_number, holder, status="Held", minutes=DEFAULT_HOLD_MINUTES, booking=None):
    """Attempt to claim (schedule, seat_number) for `holder`.

    Succeeds if the seat has never been claimed, is Released/Expired, or is
    already held/converted by this same `holder`. Raises frappe.ValidationError
    otherwise. Returns the Seat Hold document on success.
    """
    schedule_seat = f"{schedule}|{seat_number}"
    now = now_datetime()
    expires_at = add_to_date(now, minutes=minutes)

    try:
        doc = frappe.get_doc(
            {
                "doctype": "Seat Hold",
                "schedule": schedule,
                "seat_number": seat_number,
                "schedule_seat": schedule_seat,
                "status": status,
                "held_by": holder,
                "held_at": now,
                "expires_at": expires_at,
                "booking": booking,
            }
        )
        doc.insert(ignore_permissions=True)
        return doc
    except frappe.UniqueValidationError:
        # A row for this schedule_seat already exists — raised for a
        # collision on the *unique* schedule_seat field. (frappe raises the
        # unrelated DuplicateEntryError only for a collision on `name`
        # itself, which doesn't apply here since Seat Hold autonames by hash.)
        # frappe.db's own duplicate check msgprints "... must be unique"
        # before raising; since we're recovering here rather than letting
        # that propagate, drop it so it doesn't leak into this request's
        # response and surface as a confusing popup after a call that
        # otherwise succeeded (e.g. a Booking confirming successfully).
        frappe.clear_last_message()

    # Someone else already has a row for this seat. Lock it — this blocks
    # concurrent takeovers until the row's current owner's transaction
    # commits, and then reads the true, latest committed state.
    existing_name = frappe.db.get_value("Seat Hold", {"schedule_seat": schedule_seat})
    doc = frappe.get_doc("Seat Hold", existing_name, for_update=True)

    is_expired = doc.status == "Held" and get_datetime(doc.expires_at) < now
    is_free = doc.status in ("Released", "Expired") or is_expired
    owned_by_me = doc.held_by == holder and doc.status != "Released"

    if not is_free and not owned_by_me:
        if doc.status == "Converted":
            frappe.throw(_("Seat {0} is already booked.").format(seat_number))
        frappe.throw(_("Seat {0} is currently held by another user. Try another seat.").format(seat_number))

    doc.status = status
    doc.held_by = holder
    doc.held_at = now
    doc.expires_at = expires_at
    if booking:
        doc.booking = booking
    doc.save(ignore_permissions=True)
    return doc


def release_seat(schedule, seat_number, holder=None, force=False):
    """Release a held seat back to the pool. If `holder` is given, only that
    holder's own hold can be released (unless force=True, for admin/cancel flows)."""
    schedule_seat = f"{schedule}|{seat_number}"
    existing_name = frappe.db.get_value("Seat Hold", {"schedule_seat": schedule_seat})
    if not existing_name:
        return None

    doc = frappe.get_doc("Seat Hold", existing_name, for_update=True)

    if not force and holder and doc.held_by != holder:
        frappe.throw(_("Seat {0} is not held by you.").format(seat_number))

    doc.status = "Released"
    doc.save(ignore_permissions=True)
    return doc


def release_booking_seats(booking_name):
    """Release every Seat Hold linked to a cancelled Booking."""
    for name in frappe.get_all("Seat Hold", filters={"booking": booking_name}, pluck="name"):
        doc = frappe.get_doc("Seat Hold", name, for_update=True)
        doc.status = "Released"
        doc.booking = None
        doc.save(ignore_permissions=True)


def get_seat_state(schedule):
    """Return {seat_number: {"status": ..., "expires_at": ...}} for every
    non-Released, non-Expired Seat Hold on this Schedule — used to grey out
    seats in the seat map (both actively held and already-booked seats)."""
    now = now_datetime()
    rows = frappe.get_all(
        "Seat Hold",
        filters={"schedule": schedule, "status": ["in", ("Held", "Converted")]},
        fields=["seat_number", "status", "expires_at", "held_by"],
    )
    state = {}
    for row in rows:
        if row.status == "Held" and get_datetime(row.expires_at) < now:
            continue  # lapsed — treat as free until the scheduler or next claim catches up
        state[row.seat_number] = {"status": row.status, "expires_at": row.expires_at, "held_by": row.held_by}
    return state


def expire_stale_holds():
    """Scheduled job: flip lapsed Held rows to Expired. Purely for state
    hygiene/reporting — claim_seat() already treats a lapsed Held row as free
    in real time, so this doesn't gate seat availability."""
    frappe.db.sql(
        """
        UPDATE `tabSeat Hold`
        SET status = 'Expired'
        WHERE status = 'Held' AND expires_at < %(now)s
        """,
        {"now": now_datetime()},
    )
