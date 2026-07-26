import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, now_datetime


class TestSchedule(FrappeTestCase):
    def setUp(self):
        self.bus_type = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Test Schedule Bus Type"}
        ).insert()
        self.bus = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test Schedule Bus",
                "registration_number": "TS-SCH-0001",
                "bus_type": self.bus_type.name,
                "capacity": 40,
            }
        ).insert()
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Sched Source", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Sched Dest", "city": "Bengaluru"}
        ).insert()
        self.route = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Test Sched Route",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 570,
                "duration": 9 * 3600,
            }
        ).insert()
        self.driver = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-SCH-DRV-001",
                "driver_name": "Test Schedule Driver",
                "phone": "9876500001",
                "license_number": "TEST-SCH-LIC-001",
                "license_expiry_date": add_days(frappe.utils.today(), 365),
                "status": "Active",
            }
        ).insert()
        self.conductor = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-SCH-CON-001",
                "conductor_name": "Test Schedule Conductor",
                "phone": "9876500002",
                "status": "Active",
            }
        ).insert()
        self.departure = add_to_date(now_datetime(), days=1)
        self.arrival = add_to_date(self.departure, hours=9)

    def tearDown(self):
        frappe.db.rollback()

    def make_schedule(self, **overrides):
        data = {
            "doctype": "Schedule",
            "bus": self.bus.name,
            "route": self.route.name,
            "departure_time": self.departure,
            "arrival_time": self.arrival,
            "fare": 1200,
            "driver": self.driver.name,
            "conductor": self.conductor.name,
        }
        data.update(overrides)
        return frappe.get_doc(data)

    def test_create_schedule_sets_seat_counts(self):
        doc = self.make_schedule().insert()
        self.assertTrue(doc.name.startswith("SCH-"))
        self.assertEqual(doc.total_seats, 40)
        self.assertEqual(doc.booked_seats, 0)
        self.assertEqual(doc.available_seats, 40)

    def test_departure_after_arrival_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            self.make_schedule(
                departure_time=self.arrival, arrival_time=self.departure
            ).insert()

    def test_zero_fare_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            self.make_schedule(fare=0).insert()

    def test_inactive_driver_blocked(self):
        self.driver.status = "Suspended"
        self.driver.save()
        with self.assertRaises(frappe.ValidationError):
            self.make_schedule().insert()

    def test_overlapping_bus_schedule_blocked(self):
        self.make_schedule().insert()
        with self.assertRaises(frappe.ValidationError):
            self.make_schedule(
                departure_time=add_to_date(self.departure, hours=2),
                arrival_time=add_to_date(self.arrival, hours=2),
            ).insert()

    def test_increase_and_decrease_booked_seats(self):
        doc = self.make_schedule().insert()
        doc.increase_booked_seats(5)
        doc.reload()
        self.assertEqual(doc.booked_seats, 5)
        self.assertEqual(doc.available_seats, 35)

        doc.decrease_booked_seats(5)
        doc.reload()
        self.assertEqual(doc.booked_seats, 0)
        self.assertEqual(doc.available_seats, 40)
