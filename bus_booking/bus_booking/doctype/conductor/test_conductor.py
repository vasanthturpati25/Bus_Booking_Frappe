import frappe
from frappe.tests.utils import FrappeTestCase


class TestConductor(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_create_conductor(self):
        doc = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-CON-001",
                "conductor_name": "Test Conductor One",
                "phone": "9876543210",
                "status": "Active",
            }
        ).insert()
        self.assertTrue(doc.name.startswith("CON-"))

    def test_invalid_phone_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Conductor",
                    "employee_id": "TEST-CON-002",
                    "conductor_name": "Test Conductor Bad Phone",
                    "phone": "12345",
                    "status": "Active",
                }
            ).insert()
