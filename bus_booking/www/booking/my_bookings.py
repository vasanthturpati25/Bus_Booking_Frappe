import frappe

from bus_booking.api.booking import get_booking_history

no_cache = 1


def get_context(context):
    self_url = "/booking/my-bookings"
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = f"/booking/login?redirect-to={self_url}"
        raise frappe.Redirect

    context.title = "My Bookings"
    bookings = get_booking_history()["data"]

    for row in bookings:
        row["ticket"] = frappe.db.get_value("Ticket", {"booking": row["name"]}, "name")
        route = frappe.db.get_value("Schedule", row["schedule"], "route")
        row["route_name"] = frappe.db.get_value("Route", route, "route_name") if route else None

    context.bookings = bookings
    return context
