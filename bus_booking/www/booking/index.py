import frappe
import frappe.utils

from bus_booking.ai import openai_client

no_cache = 1


def get_context(context):
    context.title = "Bus Booking"
    context.today = frappe.utils.today()
    context.bus_stops = frappe.get_all(
        "Bus Stop",
        filters={"is_active": 1},
        fields=["name", "stop_name", "city"],
        order_by="stop_name asc",
    )
    context.ai_search_enabled = openai_client.is_configured()
    return context
