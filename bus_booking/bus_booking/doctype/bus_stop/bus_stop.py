import frappe
from frappe.model.document import Document


class BusStop(Document):
    def validate(self):
        self.validate_coordinates()
        self.validate_duplicate_stop()

    def validate_coordinates(self):
        """Latitude must be between -90 and 90, longitude between -180 and 180."""
        if self.latitude and not (-90 <= self.latitude <= 90):
            frappe.throw("Latitude must be between -90 and 90.")

        if self.longitude and not (-180 <= self.longitude <= 180):
            frappe.throw("Longitude must be between -180 and 180.")

    def validate_duplicate_stop(self):
        """Avoid creating the exact same stop name in the same city twice."""
        existing = frappe.db.exists(
            "Bus Stop",
            {
                "stop_name": self.stop_name,
                "city": self.city,
                "name": ["!=", self.name],
            },
        )
        if existing:
            frappe.throw(
                f"A Bus Stop named '{self.stop_name}' already exists in {self.city}."
            )

    def on_trash(self):
        """Prevent deletion if any Route references this stop in its child table."""
        linked = frappe.db.exists("Route Stop", {"bus_stop": self.name})
        if linked:
            frappe.throw(
                f"Cannot delete {self.name}. It is used in one or more Routes."
            )
