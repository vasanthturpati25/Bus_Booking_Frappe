import hashlib
import hmac
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, now_datetime

from bus_booking.api.booking import confirm_booking, create_booking
from bus_booking.api.payment import create_razorpay_order, razorpay_webhook, verify_razorpay_payment
from bus_booking.api.seat import lock_seat

RAZORPAY_KEY_SECRET = "rzp_test_secret"
RAZORPAY_WEBHOOK_SECRET = "rzp_test_webhook_secret"


class _FakeRequest:
    """Stand-in for the werkzeug request frappe.request normally proxies to
    — razorpay_webhook reads the raw body + a header off it directly. Also
    needs a `host` because the webhook's success path issues a Ticket,
    whose QR code generation incidentally reads frappe.local.request.host
    via frappe.utils.get_url()."""

    host = "bus.local"

    def __init__(self, body, headers):
        self._body = body
        self.headers = headers

    def get_data(self):
        return self._body


class TestRazorpayPayment(FrappeTestCase):
    def setUp(self):
        self.bus_type = frappe.get_doc({"doctype": "Bus Type", "bus_type_name": "Test RZP Bus Type"}).insert()
        self.bus = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test RZP Bus",
                "registration_number": "TS-RZP-0001",
                "bus_type": self.bus_type.name,
                "capacity": 10,
            }
        ).insert()
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test RZP Source", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test RZP Dest", "city": "Bengaluru"}
        ).insert()
        self.route = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Test RZP Route",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 570,
                "duration": 9 * 3600,
            }
        ).insert()
        self.driver = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-RZP-DRV-001",
                "driver_name": "Test RZP Driver",
                "phone": "9876910001",
                "license_number": "TEST-RZP-LIC-001",
                "license_expiry_date": add_days(frappe.utils.today(), 365),
                "status": "Active",
            }
        ).insert()
        self.conductor = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-RZP-CON-001",
                "conductor_name": "Test RZP Conductor",
                "phone": "9876910002",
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
                "last_name": "RZP Passenger",
                "phone": "9876910003",
                "phone_verified": 1,
            }
        ).insert()

        frappe.conf.update(
            {
                "razorpay_key_id": "rzp_test_key",
                "razorpay_key_secret": RAZORPAY_KEY_SECRET,
                "razorpay_webhook_secret": RAZORPAY_WEBHOOK_SECRET,
            }
        )
        self.addCleanup(
            lambda: [
                frappe.conf.pop(k, None)
                for k in ("razorpay_key_id", "razorpay_key_secret", "razorpay_webhook_secret")
            ]
        )

    def tearDown(self):
        frappe.local.request = None
        frappe.db.rollback()

    def _confirmed_booking(self, seat):
        lock_seat(schedule=self.schedule.name, seat_number=seat)
        created = create_booking(
            passenger=self.passenger.name,
            schedule=self.schedule.name,
            seats=[{"seat_number": seat, "passenger_name": "Test RZP Passenger", "fare": 1000}],
        )
        confirm_booking(name=created["data"]["name"])
        return created["data"]["name"]

    @patch("bus_booking.razorpay_gateway.create_order")
    def test_create_razorpay_order(self, mock_create_order):
        mock_create_order.return_value = {"id": "order_ABC123", "amount": 105000, "currency": "INR"}
        booking_name = self._confirmed_booking("B1")

        result = create_razorpay_order(booking=booking_name)

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["order_id"], "order_ABC123")
        payment = frappe.get_doc("Payment", result["data"]["payment_name"])
        self.assertEqual(payment.gateway_order_id, "order_ABC123")
        self.assertEqual(payment.payment_status, "Pending")

    @patch("bus_booking.razorpay_gateway.create_order")
    def test_verify_razorpay_payment_success_confirms_booking(self, mock_create_order):
        mock_create_order.return_value = {"id": "order_XYZ789", "amount": 105000, "currency": "INR"}
        booking_name = self._confirmed_booking("B2")
        order_result = create_razorpay_order(booking=booking_name)
        payment_name = order_result["data"]["payment_name"]

        signature = hmac.new(
            RAZORPAY_KEY_SECRET.encode(), b"order_XYZ789|pay_FAKE456", hashlib.sha256
        ).hexdigest()

        result = verify_razorpay_payment(
            payment_name=payment_name,
            razorpay_order_id="order_XYZ789",
            razorpay_payment_id="pay_FAKE456",
            razorpay_signature=signature,
        )

        self.assertTrue(result["success"])
        payment = frappe.get_doc("Payment", payment_name)
        self.assertEqual(payment.payment_status, "Success")
        self.assertEqual(payment.docstatus, 1)
        self.assertEqual(frappe.db.get_value("Booking", booking_name, "status"), "Confirmed")

    @patch("bus_booking.razorpay_gateway.create_order")
    def test_verify_razorpay_payment_bad_signature_rejected(self, mock_create_order):
        mock_create_order.return_value = {"id": "order_BAD001", "amount": 105000, "currency": "INR"}
        booking_name = self._confirmed_booking("B3")
        order_result = create_razorpay_order(booking=booking_name)
        payment_name = order_result["data"]["payment_name"]

        with self.assertRaises(frappe.ValidationError):
            verify_razorpay_payment(
                payment_name=payment_name,
                razorpay_order_id="order_BAD001",
                razorpay_payment_id="pay_FAKE999",
                razorpay_signature="not-a-real-signature",
            )

        payment = frappe.get_doc("Payment", payment_name)
        self.assertEqual(payment.payment_status, "Pending")
        self.assertEqual(payment.docstatus, 0)

    @patch("bus_booking.razorpay_gateway.create_order")
    def test_webhook_captures_payment_and_issues_ticket_idempotently(self, mock_create_order):
        mock_create_order.return_value = {"id": "order_WH001", "amount": 105000, "currency": "INR"}
        booking_name = self._confirmed_booking("B4")
        order_result = create_razorpay_order(booking=booking_name)
        payment_name = order_result["data"]["payment_name"]

        payload = {
            "event": "payment.captured",
            "payload": {"payment": {"entity": {"id": "pay_WH001", "order_id": "order_WH001"}}},
        }
        body = frappe.as_json(payload).encode()
        signature = hmac.new(RAZORPAY_WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()

        frappe.local.request = _FakeRequest(body, {"X-Razorpay-Signature": signature})
        result = razorpay_webhook()

        self.assertTrue(result["success"])
        payment = frappe.get_doc("Payment", payment_name)
        self.assertEqual(payment.payment_status, "Success")
        self.assertTrue(frappe.db.exists("Ticket", {"booking": booking_name}))

        # A retried delivery of the same event is a no-op, not a double-charge/double-ticket.
        frappe.local.request = _FakeRequest(body, {"X-Razorpay-Signature": signature})
        result2 = razorpay_webhook()
        self.assertTrue(result2["success"])
        self.assertEqual(frappe.db.count("Ticket", {"booking": booking_name}), 1)

    @patch("bus_booking.razorpay_gateway.create_order")
    def test_webhook_rejects_bad_signature(self, mock_create_order):
        mock_create_order.return_value = {"id": "order_WH002", "amount": 105000, "currency": "INR"}
        booking_name = self._confirmed_booking("B5")
        create_razorpay_order(booking=booking_name)

        payload = {
            "event": "payment.captured",
            "payload": {"payment": {"entity": {"id": "pay_WH002", "order_id": "order_WH002"}}},
        }
        body = frappe.as_json(payload).encode()

        frappe.local.request = _FakeRequest(body, {"X-Razorpay-Signature": "not-a-real-signature"})
        result = razorpay_webhook()

        self.assertFalse(result["success"])
