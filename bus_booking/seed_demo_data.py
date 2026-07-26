import frappe
from datetime import datetime, timedelta


def run():
    frappe.set_user("Administrator")

    # Bus Stops
    stops = [
        {"stop_name": "Hyderabad", "city": "Hyderabad", "state": "Telangana", "latitude": 17.3850, "longitude": 78.4867},
        {"stop_name": "Bangalore", "city": "Bangalore", "state": "Karnataka", "latitude": 12.9716, "longitude": 77.5946},
        {"stop_name": "Chennai", "city": "Chennai", "state": "Tamil Nadu", "latitude": 13.0827, "longitude": 80.2707},
        {"stop_name": "Vijayawada", "city": "Vijayawada", "state": "Andhra Pradesh", "latitude": 16.5062, "longitude": 80.6480},
    ]
    stop_names = {}
    for s in stops:
        if not frappe.db.exists("Bus Stop", {"stop_name": s["stop_name"]}):
            doc = frappe.get_doc({"doctype": "Bus Stop", "is_active": 1, **s})
            doc.insert()
            stop_names[s["stop_name"]] = doc.name
        else:
            stop_names[s["stop_name"]] = frappe.db.get_value("Bus Stop", {"stop_name": s["stop_name"]}, "name")

    # Bus Types
    bus_types = [
        {"bus_type_name": "AC Sleeper 2+1", "default_seat_layout": "2+1 Sleeper", "description": "AC Sleeper coach"},
        {"bus_type_name": "Non-AC Seater 2+2", "default_seat_layout": "2+2", "description": "Non-AC seater coach"},
    ]
    bus_type_names = {}
    for bt in bus_types:
        if not frappe.db.exists("Bus Type", {"bus_type_name": bt["bus_type_name"]}):
            doc = frappe.get_doc({"doctype": "Bus Type", "is_active": 1, **bt}).insert()
            bus_type_names[bt["bus_type_name"]] = doc.name
        else:
            bus_type_names[bt["bus_type_name"]] = frappe.db.get_value("Bus Type", {"bus_type_name": bt["bus_type_name"]}, "name")

    # Buses
    buses = [
        {"bus_name": "Vasanth Travels", "registration_number": "TG10A2341", "bus_type": "AC Sleeper 2+1",
         "capacity": 40, "operator": "Vasanth Travels", "status": "Active",
         "has_wifi": 1, "has_charging_point": 1, "has_water_bottle": 1, "has_blanket": 1},
        {"bus_name": "SRM Transports", "registration_number": "AP09B5678", "bus_type": "Non-AC Seater 2+2",
         "capacity": 50, "operator": "SRM Transports", "status": "Active",
         "has_wifi": 0, "has_charging_point": 1, "has_water_bottle": 0, "has_blanket": 0},
    ]
    bus_names = {}
    for b in buses:
        if not frappe.db.exists("Bus", {"registration_number": b["registration_number"]}):
            doc = frappe.get_doc({**b, "doctype": "Bus", "bus_type": bus_type_names[b["bus_type"]]}).insert()
            bus_names[b["bus_name"]] = doc.name
        else:
            bus_names[b["bus_name"]] = frappe.db.get_value("Bus", {"registration_number": b["registration_number"]}, "name")

    # Drivers
    drivers = [
        {"employee_id": "EMP-DRV-001", "driver_name": "Ramesh Kumar", "phone": "9876500001",
         "license_number": "DL1420110012345", "license_expiry_date": "2028-05-15", "experience_years": 12, "status": "Active"},
        {"employee_id": "EMP-DRV-002", "driver_name": "Suresh Babu", "phone": "9876500002",
         "license_number": "DL1420110067890", "license_expiry_date": "2027-11-20", "experience_years": 8, "status": "Active"},
    ]
    driver_names = {}
    for d in drivers:
        if not frappe.db.exists("Driver", {"employee_id": d["employee_id"]}):
            doc = frappe.get_doc({"doctype": "Driver", **d}).insert()
            driver_names[d["driver_name"]] = doc.name
        else:
            driver_names[d["driver_name"]] = frappe.db.get_value("Driver", {"employee_id": d["employee_id"]}, "name")

    # Conductors
    conductors = [
        {"employee_id": "EMP-CON-001", "conductor_name": "Anil Reddy", "phone": "9876500003", "status": "Active"},
        {"employee_id": "EMP-CON-002", "conductor_name": "Vijay Kumar", "phone": "9876500004", "status": "Active"},
    ]
    conductor_names = {}
    for c in conductors:
        if not frappe.db.exists("Conductor", {"employee_id": c["employee_id"]}):
            doc = frappe.get_doc({"doctype": "Conductor", **c}).insert()
            conductor_names[c["conductor_name"]] = doc.name
        else:
            conductor_names[c["conductor_name"]] = frappe.db.get_value("Conductor", {"employee_id": c["employee_id"]}, "name")

    # Routes
    routes = [
        {"route_name": "Hyderabad - Bangalore", "source": "Hyderabad", "destination": "Bangalore",
         "distance": 570.0, "duration": 36000, "is_active": 1,
         "stops": [
             {"bus_stop": "Vijayawada", "sequence": 1, "distance_from_source": 275, "arrival_offset_minutes": 300},
         ]},
        {"route_name": "Chennai - Hyderabad", "source": "Chennai", "destination": "Hyderabad",
         "distance": 630.0, "duration": 39600, "is_active": 1,
         "stops": [
             {"bus_stop": "Vijayawada", "sequence": 1, "distance_from_source": 460, "arrival_offset_minutes": 420},
         ]},
    ]
    route_names = {}
    for r in routes:
        if not frappe.db.exists("Route", {"route_name": r["route_name"]}):
            stops_data = r.pop("stops")
            doc = frappe.get_doc({
                "doctype": "Route",
                **r,
                "source": stop_names[r["source"]],
                "destination": stop_names[r["destination"]],
                "stops": [{**s, "bus_stop": stop_names[s["bus_stop"]]} for s in stops_data],
            }).insert()
            route_names[r["route_name"]] = doc.name
        else:
            route_names[r["route_name"]] = frappe.db.get_value("Route", {"route_name": r["route_name"]}, "name")

    # Schedules
    now = datetime.now()
    schedules = [
        {"bus": "Vasanth Travels", "route": "Hyderabad - Bangalore",
         "departure_time": now + timedelta(days=1, hours=2), "arrival_time": now + timedelta(days=1, hours=12),
         "fare": 1200, "total_seats": 40, "driver": "Ramesh Kumar", "conductor": "Anil Reddy", "status": "Scheduled"},
        {"bus": "SRM Transports", "route": "Chennai - Hyderabad",
         "departure_time": now + timedelta(days=2, hours=3), "arrival_time": now + timedelta(days=2, hours=14),
         "fare": 900, "total_seats": 50, "driver": "Suresh Babu", "conductor": "Vijay Kumar", "status": "Scheduled"},
        {"bus": "Vasanth Travels", "route": "Chennai - Hyderabad",
         "departure_time": now + timedelta(days=3, hours=1), "arrival_time": now + timedelta(days=3, hours=12),
         "fare": 1350, "total_seats": 40, "driver": "Ramesh Kumar", "conductor": "Anil Reddy", "status": "Scheduled"},
    ]
    schedule_names = []
    for s in schedules:
        exists = frappe.db.exists("Schedule", {
            "bus": bus_names[s["bus"]],
            "route": route_names[s["route"]],
            "departure_time": s["departure_time"],
        })
        if not exists:
            doc = frappe.get_doc({
                "doctype": "Schedule",
                "bus": bus_names[s["bus"]],
                "route": route_names[s["route"]],
                "departure_time": s["departure_time"],
                "arrival_time": s["arrival_time"],
                "fare": s["fare"],
                "total_seats": s["total_seats"],
                "booked_seats": 0,
                "available_seats": s["total_seats"],
                "driver": driver_names[s["driver"]],
                "conductor": conductor_names[s["conductor"]],
                "status": s["status"],
            }).insert()
            schedule_names.append(doc.name)
        else:
            schedule_names.append(exists)

    # Passengers
    passengers = [
        {"first_name": "Arjun", "last_name": "Reddy", "phone": "9876543211", "email": "arjun.reddy@example.com", "gender": "Male"},
        {"first_name": "Priya", "last_name": "Sharma", "phone": "9876543212", "email": "priya.sharma@example.com", "gender": "Female"},
        {"first_name": "Kiran", "last_name": "Rao", "phone": "9876543213", "email": "kiran.rao@example.com", "gender": "Male"},
    ]
    passenger_names = {}
    for p in passengers:
        if not frappe.db.exists("Passenger", {"phone": p["phone"]}):
            doc = frappe.get_doc({"doctype": "Passenger", **p}).insert()
            passenger_names[p["phone"]] = doc.name
        else:
            passenger_names[p["phone"]] = frappe.db.get_value("Passenger", {"phone": p["phone"]}, "name")

    # Bookings
    bookings = [
        {"passenger": "9876543211", "schedule": schedule_names[0], "seats": [
            {"seat_number": "U1", "passenger_name": "Arjun Reddy", "fare": 1200, "status": "Booked"},
        ], "status": "Confirmed"},
        {"passenger": "9876543212", "schedule": schedule_names[1], "seats": [
            {"seat_number": "L3", "passenger_name": "Priya Sharma", "fare": 900, "status": "Booked"},
            {"seat_number": "L4", "passenger_name": "Kiran Rao", "fare": 900, "status": "Booked"},
        ], "status": "Confirmed"},
    ]
    for b in bookings:
        fare_total = sum(s["fare"] for s in b["seats"])
        exists = frappe.db.exists("Booking", {
            "passenger": passenger_names[b["passenger"]],
            "schedule": b["schedule"],
        })
        if not exists:
            frappe.get_doc({
                "doctype": "Booking",
                "passenger": passenger_names[b["passenger"]],
                "schedule": b["schedule"],
                "booking_date": now,
                "status": b["status"],
                "seats": b["seats"],
                "fare_total": fare_total,
                "amount": fare_total,
            }).insert()
            frappe.db.set_value("Schedule", b["schedule"], "booked_seats",
                                 frappe.db.get_value("Schedule", b["schedule"], "booked_seats") + len(b["seats"]))
            frappe.db.set_value("Schedule", b["schedule"], "available_seats",
                                 frappe.db.get_value("Schedule", b["schedule"], "available_seats") - len(b["seats"]))

    frappe.db.commit()
    print("Demo data seeded successfully.")
