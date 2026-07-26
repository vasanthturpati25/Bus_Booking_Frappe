import frappe
from frappe.tests.utils import FrappeTestCase


class TestBus(FrappeTestCase):
    def setUp(self):
        self.bus_type = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Test Bus Type for Bus"}
        ).insert()

    def tearDown(self):
        frappe.db.rollback()

    def test_create_bus(self):
        doc = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test Bus One",
                "registration_number": "tg09az1234",
                "bus_type": self.bus_type.name,
                "capacity": 40,
                "status": "Active",
            }
        ).insert()
        self.assertTrue(doc.name.startswith("BUS-"))
        self.assertEqual(doc.registration_number, "TG09AZ1234")

    def test_zero_capacity_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Bus",
                    "bus_name": "Test Bus Zero Capacity",
                    "registration_number": "TG09AZ9999",
                    "bus_type": self.bus_type.name,
                    "capacity": 0,
                    "status": "Active",
                }
            ).insert()

    def test_duplicate_registration_blocked(self):
        frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Test Bus Dup 1",
                "registration_number": "TG09AZ5555",
                "bus_type": self.bus_type.name,
                "capacity": 40,
            }
        ).insert()

        with self.assertRaises(frappe.DuplicateEntryError):
            frappe.get_doc(
                {
                    "doctype": "Bus",
                    "bus_name": "Test Bus Dup 2",
                    "registration_number": "TG09AZ5555",
                    "bus_type": self.bus_type.name,
                    "capacity": 30,
                }
            ).insert()
