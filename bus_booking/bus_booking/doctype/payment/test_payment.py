import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, now_datetime


class TestPayment(FrappeTestCase):
    def setUp(self):
        self.bus_type = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Test Payment Bus Type"}
        ).insert()
        self.bus = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test Payment Bus",
                "registration_number": "TS-PAY-0001",
                "bus_type": self.bus_type.name,
                "capacity": 10,
            }
        ).insert()
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Pay Source", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Pay Dest", "city": "Bengaluru"}
        ).insert()
        self.route = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Test Pay Route",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 570,
                "duration": 9 * 3600,
            }
        ).insert()
        self.driver = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-PAY-DRV-001",
                "driver_name": "Test Payment Driver",
                "phone": "9876700001",
                "license_number": "TEST-PAY-LIC-001",
                "license_expiry_date": add_days(frappe.utils.today(), 365),
                "status": "Active",
            }
        ).insert()
        self.conductor = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-PAY-CON-001",
                "conductor_name": "Test Payment Conductor",
                "phone": "9876700002",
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
                "last_name": "Payer",
                "phone": "9876700003",
            }
        ).insert()
        self.booking = frappe.get_doc(
            {
                "doctype": "Booking",
                "passenger": self.passenger.name,
                "schedule": self.schedule.name,
                "seats": [{"seat_number": "A1", "passenger_name": "Test Payer", "fare": 1000}],
            }
        ).insert()
        self.booking.submit()

    def tearDown(self):
        frappe.db.rollback()

    def make_payment(self, **overrides):
        data = {
            "doctype": "Payment",
            "booking": self.booking.name,
            "payment_method": "UPI",
            "transaction_id": "TXN-TEST-0001",
            "amount": self.booking.amount,
            "payment_status": "Success",
        }
        data.update(overrides)
        return frappe.get_doc(data)

    def test_create_payment(self):
        doc = self.make_payment().insert()
        self.assertTrue(doc.name.startswith("PAY-"))

    def test_amount_mismatch_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            self.make_payment(amount=self.booking.amount + 100).insert()

    def test_missing_transaction_id_blocked_for_non_cash(self):
        with self.assertRaises(frappe.ValidationError):
            self.make_payment(transaction_id="").insert()

    def test_cash_payment_does_not_need_transaction_id(self):
        doc = self.make_payment(payment_method="Cash", transaction_id="").insert()
        self.assertEqual(doc.payment_method, "Cash")

    def test_pending_status_blocks_submit(self):
        doc = self.make_payment(payment_status="Pending").insert()
        with self.assertRaises(frappe.ValidationError):
            doc.submit()

    def test_successful_payment_confirms_booking(self):
        doc = self.make_payment(payment_status="Success").insert()
        doc.submit()

        self.booking.reload()
        self.assertEqual(self.booking.status, "Confirmed")

    def test_failed_payment_marks_booking_pending(self):
        doc = self.make_payment(payment_status="Failed").insert()
        doc.submit()

        self.booking.reload()
        self.assertEqual(self.booking.status, "Pending Payment")
