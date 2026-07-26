import frappe

from bus_booking.api.schedule import search_schedules

no_cache = 1


def get_context(context):
    context.title = "Search Results"

    source = frappe.form_dict.get("source")
    destination = frappe.form_dict.get("destination")
    date = frappe.form_dict.get("date")

    context.source = source
    context.destination = destination
    context.date = date

    if not (source and destination):
        context.schedules = []
        return context

    context.source_name = frappe.db.get_value("Bus Stop", source, "stop_name") or source
    context.destination_name = frappe.db.get_value("Bus Stop", destination, "stop_name") or destination

    result = search_schedules(source, destination, date)
    context.schedules = result.get("data", [])
    return context
