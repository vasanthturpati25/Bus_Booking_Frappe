import frappe
from frappe.tests.utils import FrappeTestCase


class TestBusStop(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_create_bus_stop(self):
        doc = frappe.get_doc(
            {
                "doctype": "Bus Stop",
                "stop_name": "Test MGBS",
                "city": "Hyderabad",
                "state": "Telangana",
                "latitude": 17.3753,
                "longitude": 78.4744,
            }
        ).insert()
        self.assertTrue(doc.name.startswith("STOP-"))

    def test_invalid_latitude_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Bus Stop",
                    "stop_name": "Test Bad Lat",
                    "city": "Hyderabad",
                    "latitude": 999,
                }
            ).insert()

    def test_duplicate_stop_in_city_blocked(self):
        frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test JBS", "city": "Hyderabad"}
        ).insert()

        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {"doctype": "Bus Stop", "stop_name": "Test JBS", "city": "Hyderabad"}
            ).insert()
