import frappe
from frappe.tests.utils import FrappeTestCase


class TestBusType(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_create_bus_type(self):
        doc = frappe.get_doc(
            {
                "doctype": "Bus Type",
                "bus_type_name": "Test AC Sleeper",
                "is_active": 1,
            }
        ).insert()
        self.assertTrue(doc.name.startswith("BUST-"))
        self.assertEqual(doc.bus_type_name, "Test AC Sleeper")

    def test_duplicate_name_blocked(self):
        frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Test Luxury"}
        ).insert()

        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {"doctype": "Bus Type", "bus_type_name": "Test Luxury"}
            ).insert()

    def test_name_is_trimmed(self):
        doc = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "  Test Non AC  "}
        ).insert()
        self.assertEqual(doc.bus_type_name, "Test Non AC")
