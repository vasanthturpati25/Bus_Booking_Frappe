import frappe
from frappe.model.document import Document


class Bus(Document):
    def validate(self):
        self.validate_capacity()
        self.validate_registration_number()

    def validate_capacity(self):
        if self.capacity <= 0:
            frappe.throw("Capacity must be greater than 0.")

    def validate_registration_number(self):
        self.registration_number = self.registration_number.strip().upper()

    def on_update(self):
        """If a bus is moved to Retired or Under Maintenance, warn (not block)
        if it has upcoming schedules — handled in Phase 2 once Schedule exists."""
        if self.has_value_changed("status") and self.status != "Active":
            frappe.msgprint(
                f"Bus {self.name} status changed to {self.status}. "
                f"Remember to review any upcoming Schedules using this bus.",
                alert=True,
            )

    def on_trash(self):
        """Prevent deletion if any Schedule references this bus.
        Schedule doesn't exist yet in Phase 1, so this check is wrapped safely."""
        if frappe.db.table_exists("Schedule"):
            linked = frappe.db.exists("Schedule", {"bus": self.name})
            if linked:
                frappe.throw(
                    f"Cannot delete {self.name}. It is linked to one or more Schedules."
                )
