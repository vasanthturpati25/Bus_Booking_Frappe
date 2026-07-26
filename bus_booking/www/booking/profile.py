import frappe
from frappe.utils import quote

from bus_booking.api.auth import get_session_phone

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        redirect_to = frappe.form_dict.get("redirect-to") or "/booking/profile"
        frappe.local.flags.redirect_location = f"/booking/login?redirect-to={quote(redirect_to)}"
        raise frappe.Redirect

    existing = frappe.db.get_value("Passenger", {"linked_user": frappe.session.user}, "name")
    if existing:
        frappe.local.flags.redirect_location = frappe.form_dict.get("redirect-to") or "/booking"
        raise frappe.Redirect

    context.title = "Complete Your Profile"
    context.redirect_to = frappe.form_dict.get("redirect-to") or "/booking"
    # Locked to the phone this session verified via OTP at login — a
    # Passenger's phone must always be the one that was actually verified,
    # never an arbitrary typed value, or phone_verified would be a lie.
    context.verified_phone = get_session_phone()
    return context
