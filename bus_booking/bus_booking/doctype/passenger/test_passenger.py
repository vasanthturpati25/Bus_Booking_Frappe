import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today


class TestPassenger(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_create_passenger(self):
        doc = frappe.get_doc(
            {
                "doctype": "Passenger",
                "first_name": "Test",
                "last_name": "Passenger",
                "phone": "9876543210",
                "email": "test.passenger@example.com",
                "gender": "Male",
                "dob": "1995-05-15",
            }
        ).insert()
        self.assertTrue(doc.name.startswith("PASS-"))
        self.assertEqual(doc.full_name, "Test Passenger")

    def test_invalid_phone_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Passenger",
                    "first_name": "Bad",
                    "last_name": "Phone",
                    "phone": "123",
                }
            ).insert()

    def test_invalid_email_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Passenger",
                    "first_name": "Bad",
                    "last_name": "Email",
                    "phone": "9876543211",
                    "email": "not-an-email",
                }
            ).insert()

    def test_future_dob_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Passenger",
                    "first_name": "Future",
                    "last_name": "Born",
                    "phone": "9876543212",
                    "dob": add_days(today(), 365),
                }
            ).insert()

    def test_get_age(self):
        doc = frappe.get_doc(
            {
                "doctype": "Passenger",
                "first_name": "Age",
                "last_name": "Check",
                "phone": "9876543213",
                "dob": "2000-01-01",
            }
        ).insert()
        self.assertIsInstance(doc.get_age(), int)
        self.assertGreaterEqual(doc.get_age(), 24)
