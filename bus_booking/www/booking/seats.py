import frappe
from frappe.utils import quote

no_cache = 1


def get_context(context):
    schedule_name = frappe.form_dict.get("schedule")
    if not schedule_name:
        frappe.local.flags.redirect_location = "/booking"
        raise frappe.Redirect

    self_url = f"/booking/seats?schedule={quote(schedule_name)}"

    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = f"/booking/login?redirect-to={quote(self_url)}"
        raise frappe.Redirect

    passenger = frappe.db.get_value("Passenger", {"linked_user": frappe.session.user}, "name")
    if not passenger:
        frappe.local.flags.redirect_location = f"/booking/profile?redirect-to={quote(self_url)}"
        raise frappe.Redirect

    schedule = frappe.get_doc("Schedule", schedule_name)
    route = frappe.get_doc("Route", schedule.route)

    context.title = "Select Seats"
    context.schedule = schedule
    context.route_name = route.route_name
    context.source_name = frappe.db.get_value("Bus Stop", route.source, "stop_name")
    context.destination_name = frappe.db.get_value("Bus Stop", route.destination, "stop_name")
    return context
