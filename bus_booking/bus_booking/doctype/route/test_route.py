import frappe
from frappe.tests.utils import FrappeTestCase


class TestRoute(FrappeTestCase):
    def setUp(self):
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Source Stop", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Dest Stop", "city": "Bengaluru"}
        ).insert()
        self.midway = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test Midway Stop", "city": "Kurnool"}
        ).insert()

    def tearDown(self):
        frappe.db.rollback()

    def test_create_route(self):
        doc = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Test Hyderabad to Bengaluru",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 570,
                "duration": 9 * 3600,
            }
        ).insert()
        self.assertTrue(doc.name.startswith("ROUTE-"))

    def test_same_source_destination_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Route",
                    "route_name": "Test Invalid Route",
                    "source": self.source.name,
                    "destination": self.source.name,
                    "distance": 100,
                    "duration": 3600,
                }
            ).insert()

    def test_zero_distance_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Route",
                    "route_name": "Test Zero Distance",
                    "source": self.source.name,
                    "destination": self.destination.name,
                    "distance": 0,
                    "duration": 3600,
                }
            ).insert()

    def test_duplicate_stop_sequence_blocked(self):
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(
                {
                    "doctype": "Route",
                    "route_name": "Test Duplicate Sequence",
                    "source": self.source.name,
                    "destination": self.destination.name,
                    "distance": 570,
                    "duration": 9 * 3600,
                    "stops": [
                        {"bus_stop": self.midway.name, "sequence": 1, "distance_from_source": 200},
                        {"bus_stop": self.midway.name, "sequence": 1, "distance_from_source": 250},
                    ],
                }
            ).insert()
