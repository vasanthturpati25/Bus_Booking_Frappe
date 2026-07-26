import frappe
from frappe.model.document import Document


class BusType(Document):
    def validate(self):
        self.validate_name()

    def validate_name(self):
        """Normalize and enforce uniqueness of bus_type_name (case-insensitive)."""
        self.bus_type_name = self.bus_type_name.strip()

        existing = frappe.db.exists(
            "Bus Type",
            {
                "bus_type_name": self.bus_type_name,
                "name": ["!=", self.name],
            },
        )
        if existing:
            frappe.throw(f"Bus Type '{self.bus_type_name}' already exists.")

    def on_trash(self):
        """Prevent deletion if any Bus is still linked to this Bus Type."""
        linked = frappe.db.exists("Bus", {"bus_type": self.name})
        if linked:
            frappe.throw(
                f"Cannot delete {self.name}. It is linked to one or more Bus records."
            )
