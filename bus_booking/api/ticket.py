import frappe
from frappe import _


@frappe.whitelist()
def issue_ticket(booking):
    """Generate a Ticket (with QR code) for a Confirmed Booking.
    Refuses to create a duplicate if one already exists for this Booking."""
    existing = frappe.db.exists("Ticket", {"booking": booking})
    if existing:
        return get_ticket_details(existing)

    ticket = frappe.get_doc({"doctype": "Ticket", "booking": booking})
    ticket.insert()

    return {
        "success": True,
        "message": _("Ticket issued."),
        "data": {
            "name": ticket.name,
            "booking": ticket.booking,
            "ticket_status": ticket.ticket_status,
            "qr_code": ticket.qr_code,
        },
    }


@frappe.whitelist()
def get_ticket_details(name):
    """Fetch a single Ticket's details, including its related Booking's
    schedule/seat info — convenient for a single 'view my ticket' screen."""
    ticket = frappe.get_doc("Ticket", name)
    frappe.has_permission("Ticket", doc=ticket, throw=True)

    booking = frappe.get_doc("Booking", ticket.booking)
    schedule = frappe.get_doc("Schedule", booking.schedule)

    return {
        "success": True,
        "message": "",
        "data": {
            "name": ticket.name,
            "booking": ticket.booking,
            "ticket_status": ticket.ticket_status,
            "issue_date": ticket.issue_date,
            "qr_code": ticket.qr_code,
            "seats": [row.seat_number for row in booking.seats if row.status != "Cancelled"],
            "schedule": {
                "name": schedule.name,
                "route": schedule.route,
                "departure_time": schedule.departure_time,
                "arrival_time": schedule.arrival_time,
            },
        },
    }


@frappe.whitelist()
def get_ticket_pdf_url(name):
    """Return a URL the frontend can open/download to get a PDF of the
    Ticket, rendered via the 'Bus Ticket' Print Format (built separately —
    Print Formats are not DocTypes, so they're not part of Phases 1-2)."""
    ticket = frappe.get_doc("Ticket", name)
    frappe.has_permission("Ticket", doc=ticket, throw=True)

    url = (
        f"/api/method/frappe.utils.print_format.download_pdf"
        f"?doctype=Ticket&name={frappe.utils.quote(name)}"
        f"&format=Bus%20Ticket&no_letterhead=1"
    )

    return {
        "success": True,
        "message": "",
        "data": {"pdf_url": url},
    }


@frappe.whitelist()
def cancel_ticket(name):
    """Mark a Ticket as Cancelled (used when its Booking is cancelled)."""
    ticket = frappe.get_doc("Ticket", name)
    ticket.ticket_status = "Cancelled"
    ticket.save()

    return {
        "success": True,
        "message": _("Ticket cancelled."),
        "data": {"name": ticket.name, "ticket_status": ticket.ticket_status},
    }


@frappe.whitelist()
def mark_ticket_used(name):
    """Mark a Ticket as Used — typically called by a conductor's QR scanner
    app at boarding."""
    ticket = frappe.get_doc("Ticket", name)

    if ticket.ticket_status != "Issued":
        frappe.throw(_("Only an Issued ticket can be marked as Used."))

    ticket.ticket_status = "Used"
    ticket.save()

    return {
        "success": True,
        "message": _("Ticket marked as used."),
        "data": {"name": ticket.name, "ticket_status": ticket.ticket_status},
    }
