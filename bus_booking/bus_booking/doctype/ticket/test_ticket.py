import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, now_datetime


class TestTicket(FrappeTestCase):
    def setUp(self):
        self.bus_type = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Test Ticket Bus Type"}
        ).insert()
        self.bus = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test Ticket Bus",
                "registration_number": "TS-TKT-0001",
                "bus_type": self.bus_type.name,
                "capacity": 10,
            }
        ).insert()
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Tkt Source", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Tkt Dest", "city": "Bengaluru"}
        ).insert()
        self.route = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Test Tkt Route",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 570,
                "duration": 9 * 3600,
            }
        ).insert()
        self.driver = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-TKT-DRV-001",
                "driver_name": "Test Ticket Driver",
                "phone": "9876800001",
                "license_number": "TEST-TKT-LIC-001",
                "license_expiry_date": add_days(frappe.utils.today(), 365),
                "status": "Active",
            }
        ).insert()
        self.conductor = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-TKT-CON-001",
                "conductor_name": "Test Ticket Conductor",
                "phone": "9876800002",
                "status": "Active",
            }
        ).insert()
        self.schedule = frappe.get_doc(
            {
                "doctype": "Schedule",
                "bus": self.bus.name,
                "route": self.route.name,
                "departure_time": add_to_date(now_datetime(), days=1),
                "arrival_time": add_to_date(now_datetime(), days=1, hours=9),
                "fare": 1000,
                "driver": self.driver.name,
                "conductor": self.conductor.name,
            }
        ).insert()
        self.passenger = frappe.get_doc(
            {
                "doctype": "Passenger",
                "first_name": "Test",
                "last_name": "Traveller",
                "phone": "9876800003",
            }
        ).insert()
        self.booking = frappe.get_doc(
            {
                "doctype": "Booking",
                "passenger": self.passenger.name,
                "schedule": self.schedule.name,
                "seats": [{"seat_number": "A1", "passenger_name": "Test Traveller", "fare": 1000}],
            }
        ).insert()
        self.booking.submit()

    def tearDown(self):
        frappe.db.rollback()

    def test_create_ticket_generates_qr_code(self):
        doc = frappe.get_doc({"doctype": "Ticket", "booking": self.booking.name}).insert()
        self.assertTrue(doc.name.startswith("TKT-"))
        self.assertTrue(doc.qr_code)

    def test_ticket_blocked_for_unconfirmed_booking(self):
        draft_booking = frappe.get_doc(
            {
                "doctype": "Booking",
                "passenger": self.passenger.name,
                "schedule": self.schedule.name,
                "seats": [{"seat_number": "A2", "passenger_name": "Test Traveller", "fare": 1000}],
            }
        ).insert()

        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc({"doctype": "Ticket", "booking": draft_booking.name}).insert()

    def test_duplicate_ticket_for_same_booking_blocked(self):
        frappe.get_doc({"doctype": "Ticket", "booking": self.booking.name}).insert()
        with self.assertRaises(frappe.DuplicateEntryError):
            frappe.get_doc({"doctype": "Ticket", "booking": self.booking.name}).insert()

    def test_delete_blocked_while_issued(self):
        doc = frappe.get_doc({"doctype": "Ticket", "booking": self.booking.name}).insert()
        with self.assertRaises(frappe.ValidationError):
            doc.delete()
