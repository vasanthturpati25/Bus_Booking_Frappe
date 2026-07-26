import frappe


@frappe.whitelist(allow_guest=True)
def search_schedules(source, destination, date=None):
    """Find Scheduled trips on a Route from source->destination Bus Stops,
    optionally filtered to a single travel date. Guest-accessible: powers
    the public search page. Uses get_all (not get_list) deliberately —
    Guest has no explicit permission row on Route/Schedule, and this is
    non-sensitive catalog data meant to be publicly browsable."""
    routes = frappe.get_all(
        "Route",
        filters={"source": source, "destination": destination, "is_active": 1},
        pluck="name",
    )
    if not routes:
        return {"success": True, "message": "", "data": []}

    filters = {
        "route": ["in", routes],
        "status": "Scheduled",
        "available_seats": [">", 0],
    }
    if date:
        filters["departure_time"] = ["between", [f"{date} 00:00:00", f"{date} 23:59:59"]]

    schedules = frappe.get_all(
        "Schedule",
        filters=filters,
        fields=[
            "name", "route", "bus", "departure_time", "arrival_time",
            "fare", "available_seats", "total_seats",
        ],
        order_by="departure_time asc",
    )

    route_names = {r.name: r.route_name for r in frappe.get_all(
        "Route", filters={"name": ["in", routes]}, fields=["name", "route_name"]
    )}
    for s in schedules:
        s["route_name"] = route_names.get(s["route"])

    return {"success": True, "message": "", "data": schedules}
