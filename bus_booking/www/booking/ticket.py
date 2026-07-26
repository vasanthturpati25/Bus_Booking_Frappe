import frappe
from frappe.utils import quote

from bus_booking.api.ticket import get_ticket_details, get_ticket_pdf_url

no_cache = 1


def get_context(context):
    ticket_name = frappe.form_dict.get("ticket")
    if not ticket_name:
        frappe.local.flags.redirect_location = "/booking/my-bookings"
        raise frappe.Redirect

    if frappe.session.user == "Guest":
        self_url = f"/booking/ticket?ticket={quote(ticket_name)}"
        frappe.local.flags.redirect_location = f"/booking/login?redirect-to={quote(self_url)}"
        raise frappe.Redirect

    # get_ticket_details already enforces frappe.has_permission(throw=True)
    context.title = "Your Ticket"
    context.ticket = get_ticket_details(ticket_name)["data"]
    context.pdf_url = get_ticket_pdf_url(ticket_name)["data"]["pdf_url"]
    return context
