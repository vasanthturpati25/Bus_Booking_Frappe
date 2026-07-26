import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, now_datetime

from bus_booking.api.booking import (
    cancel_booking,
    confirm_booking,
    create_booking,
    get_booking,
    get_booking_history,
)
from bus_booking.api.seat import lock_seat


class TestBookingAPI(FrappeTestCase):
    def setUp(self):
        self.bus_type = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Test API Bus Type"}
        ).insert()
        self.bus = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test API Bus",
                "registration_number": "TS-API-0001",
                "bus_type": self.bus_type.name,
                "capacity": 10,
            }
        ).insert()
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test API Source", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test API Dest", "city": "Bengaluru"}
        ).insert()
        self.route = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Test API Route",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 570,
                "duration": 9 * 3600,
            }
        ).insert()
        self.driver = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-API-DRV-001",
                "driver_name": "Test API Driver",
                "phone": "9876900001",
                "license_number": "TEST-API-LIC-001",
                "license_expiry_date": add_days(frappe.utils.today(), 365),
                "status": "Active",
            }
        ).insert()
        self.conductor = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-API-CON-001",
                "conductor_name": "Test API Conductor",
                "phone": "9876900002",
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
                "last_name": "API Passenger",
                "phone": "9876900003",
            }
        ).insert()

    def tearDown(self):
        frappe.db.rollback()

    def _hold(self, seat_number):
        """create_booking now requires the seat to already be held by the
        caller (see bus_booking.seat_lock) — this fail-fast check is what
        replaced the old naive lock_seat, which never blocked create_booking
        at all."""
        lock_seat(schedule=self.schedule.name, seat_number=seat_number)

    def test_create_booking_via_api(self):
        self._hold("A1")
        result = create_booking(
            passenger=self.passenger.name,
            schedule=self.schedule.name,
            seats=[{"seat_number": "A1", "passenger_name": "Test API Passenger", "fare": 1000}],
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["amount"], 1050)  # fare + 5% GST

    def test_confirm_booking_via_api(self):
        self._hold("A2")
        created = create_booking(
            passenger=self.passenger.name,
            schedule=self.schedule.name,
            seats=[{"seat_number": "A2", "passenger_name": "Test API Passenger", "fare": 1000}],
        )
        result = confirm_booking(name=created["data"]["name"])
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["status"], "Confirmed")

    def test_cancel_booking_via_api(self):
        self._hold("A3")
        created = create_booking(
            passenger=self.passenger.name,
            schedule=self.schedule.name,
            seats=[{"seat_number": "A3", "passenger_name": "Test API Passenger", "fare": 1000}],
        )
        confirm_booking(name=created["data"]["name"])
        result = cancel_booking(name=created["data"]["name"], reason="Test cancellation")
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["status"], "Cancelled")

    def test_get_booking_via_api(self):
        self._hold("A4")
        created = create_booking(
            passenger=self.passenger.name,
            schedule=self.schedule.name,
            seats=[{"seat_number": "A4", "passenger_name": "Test API Passenger", "fare": 1000}],
        )
        result = get_booking(name=created["data"]["name"])
        self.assertTrue(result["success"])
        self.assertEqual(len(result["data"]["seats"]), 1)
        self.assertEqual(result["data"]["seats"][0]["seat_number"], "A4")

    def test_get_booking_history_via_api(self):
        self._hold("A5")
        create_booking(
            passenger=self.passenger.name,
            schedule=self.schedule.name,
            seats=[{"seat_number": "A5", "passenger_name": "Test API Passenger", "fare": 1000}],
        )
        result = get_booking_history(passenger=self.passenger.name)
        self.assertTrue(result["success"])
        self.assertGreaterEqual(len(result["data"]), 1)

    def test_create_booking_without_seats_fails(self):
        with self.assertRaises(frappe.ValidationError):
            create_booking(passenger=self.passenger.name, schedule=self.schedule.name, seats=[])
