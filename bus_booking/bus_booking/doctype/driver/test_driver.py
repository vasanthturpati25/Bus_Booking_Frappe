import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today


class TestDriver(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_create_driver(self):
        doc = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-EMP-001",
                "driver_name": "Test Driver One",
                "phone": "9876543210",
                "license_number": "TEST-LIC-001",
                "license_expiry_date": add_days(today(), 365),
                "experience_years": 5,
                "status": "Active",
            }
        ).insert()
        self.assertTrue(doc.name.startswith("DRV-"))

    def test_expired_license_blocks_active_status(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Driver",
                    "employee_id": "TEST-EMP-002",
                    "driver_name": "Test Driver Expired",
                    "phone": "9876543211",
                    "license_number": "TEST-LIC-002",
                    "license_expiry_date": add_days(today(), -10),
                    "status": "Active",
                }
            ).insert()

    def test_negative_experience_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Driver",
                    "employee_id": "TEST-EMP-003",
                    "driver_name": "Test Driver Negative Exp",
                    "phone": "9876543212",
                    "license_number": "TEST-LIC-003",
                    "license_expiry_date": add_days(today(), 365),
                    "experience_years": -2,
                    "status": "Active",
                }
            ).insert()
