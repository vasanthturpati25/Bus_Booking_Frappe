import frappe
from frappe.utils import quote

from bus_booking import razorpay_gateway
from bus_booking.api.booking import get_booking

no_cache = 1


def get_context(context):
    booking_name = frappe.form_dict.get("booking")
    if not booking_name:
        frappe.local.flags.redirect_location = "/booking"
        raise frappe.Redirect

    self_url = f"/booking/checkout?booking={quote(booking_name)}"

    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = f"/booking/login?redirect-to={quote(self_url)}"
        raise frappe.Redirect

    booking = get_booking(booking_name)["data"]
    context.title = "Checkout"
    context.booking = booking

    existing_ticket = frappe.db.get_value("Ticket", {"booking": booking_name}, "name")
    if booking["status"] in ("Confirmed", "Completed") and existing_ticket:
        frappe.local.flags.redirect_location = f"/booking/ticket?ticket={quote(existing_ticket)}"
        raise frappe.Redirect

    schedule = frappe.get_doc("Schedule", booking["schedule"])
    route = frappe.get_doc("Route", schedule.route)
    context.schedule = schedule
    context.route_name = route.route_name

    context.razorpay_enabled = razorpay_gateway.is_configured()
    context.razorpay_key_id = frappe.conf.get("razorpay_key_id")
    return context
