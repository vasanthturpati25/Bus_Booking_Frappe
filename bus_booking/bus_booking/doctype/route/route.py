import frappe
from frappe.model.document import Document


class Route(Document):
    def validate(self):
        self.validate_source_destination()
        self.validate_distance_and_duration()
        self.validate_and_sort_stops()

    def validate_source_destination(self):
        if self.source == self.destination:
            frappe.throw("Source and Destination cannot be the same Bus Stop.")

    def validate_distance_and_duration(self):
        if self.distance <= 0:
            frappe.throw("Distance must be greater than 0.")

        if self.duration and self.duration <= 0:
            frappe.throw("Duration must be greater than 0.")

    def validate_and_sort_stops(self):
        """Ensure intermediate stop sequence numbers are unique and in order,
        and that source/destination aren't repeated as intermediate stops."""
        if not self.stops:
            return

        seen_sequences = set()
        seen_stops = set()

        for row in self.stops:
            if row.bus_stop in (self.source, self.destination):
                frappe.throw(
                    f"Row {row.idx}: {row.bus_stop} is already the Source or "
                    f"Destination and cannot be listed as an intermediate stop."
                )

            if row.bus_stop in seen_stops:
                frappe.throw(f"Row {row.idx}: Duplicate stop {row.bus_stop} in this route.")
            seen_stops.add(row.bus_stop)

            if row.sequence in seen_sequences:
                frappe.throw(f"Row {row.idx}: Duplicate sequence number {row.sequence}.")
            seen_sequences.add(row.sequence)

        # Keep the child table physically sorted by sequence for readability
        self.stops.sort(key=lambda r: r.sequence)
        for i, row in enumerate(self.stops, start=1):
            row.idx = i
