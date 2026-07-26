import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, now_datetime


class TestBooking(FrappeTestCase):
    def setUp(self):
        self.bus_type = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Test Booking Bus Type"}
        ).insert()
        self.bus = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test Booking Bus",
                "registration_number": "TS-BKG-0001",
                "bus_type": self.bus_type.name,
                "capacity": 10,
            }
        ).insert()
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Bkg Source", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Bkg Dest", "city": "Bengaluru"}
        ).insert()
        self.route = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Test Bkg Route",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 570,
                "duration": 9 * 3600,
            }
        ).insert()
        self.driver = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-BKG-DRV-001",
                "driver_name": "Test Booking Driver",
                "phone": "9876600001",
                "license_number": "TEST-BKG-LIC-001",
                "license_expiry_date": add_days(frappe.utils.today(), 365),
                "status": "Active",
            }
        ).insert()
        self.conductor = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-BKG-CON-001",
                "conductor_name": "Test Booking Conductor",
                "phone": "9876600002",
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
                "last_name": "Booker",
                "phone": "9876600003",
            }
        ).insert()

    def tearDown(self):
        frappe.db.rollback()

    def make_booking(self, seats=None):
        seats = seats or [
            {"seat_number": "A1", "passenger_name": "Test Booker", "fare": 1000},
        ]
        return frappe.get_doc(
            {
                "doctype": "Booking",
                "passenger": self.passenger.name,
                "schedule": self.schedule.name,
                "seats": seats,
            }
        )

    def test_create_booking_calculates_amount(self):
        doc = self.make_booking().insert()
        self.assertTrue(doc.name.startswith("BKG-"))
        self.assertEqual(doc.fare_total, 1000)
        self.assertEqual(doc.gst_amount, 50)
        self.assertEqual(doc.amount, 1050)

    def test_empty_seats_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            self.make_booking(seats=[]).insert()

    def test_duplicate_seat_number_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            self.make_booking(
                seats=[
                    {"seat_number": "A1", "passenger_name": "P1", "fare": 1000},
                    {"seat_number": "A1", "passenger_name": "P2", "fare": 1000},
                ]
            ).insert()

    def test_submit_reserves_seats_on_schedule(self):
        doc = self.make_booking().insert()
        doc.submit()

        self.schedule.reload()
        self.assertEqual(self.schedule.booked_seats, 1)
        self.assertEqual(self.schedule.available_seats, 9)
        self.assertEqual(doc.status, "Confirmed")

    def test_cancel_releases_seats_on_schedule(self):
        doc = self.make_booking().insert()
        doc.submit()
        doc.cancel()

        self.schedule.reload()
        self.assertEqual(self.schedule.booked_seats, 0)
        self.assertEqual(self.schedule.available_seats, 10)
        self.assertEqual(doc.status, "Cancelled")

    def test_overbooking_blocked(self):
        seats = [
            {"seat_number": f"A{i}", "passenger_name": "Bulk", "fare": 1000}
            for i in range(1, 12)  # 11 seats, capacity is 10
        ]
        doc = self.make_booking(seats=seats).insert()
        with self.assertRaises(frappe.ValidationError):
            doc.submit()
