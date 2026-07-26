import frappe
from frappe.model.document import Document
from frappe.utils import get_datetime


class Schedule(Document):
    def validate(self):
        self.validate_times()
        self.validate_fare()
        self.set_seat_counts()
        self.validate_driver_eligibility()
        self.validate_conductor_eligibility()
        self.validate_bus_not_double_booked()

    def validate_times(self):
        if get_datetime(self.departure_time) >= get_datetime(self.arrival_time):
            frappe.throw("Departure Time must be earlier than Arrival Time.")

    def validate_fare(self):
        if self.fare <= 0:
            frappe.throw("Fare must be greater than 0.")

    def set_seat_counts(self):
        """Total Seats is copied from the Bus's Capacity. Available Seats is
        Total Seats minus Booked Seats, never recalculated downward below 0."""
        bus_capacity = frappe.db.get_value("Bus", self.bus, "capacity")
        if not bus_capacity:
            frappe.throw(f"Could not determine capacity for Bus {self.bus}.")

        self.total_seats = bus_capacity

        if self.booked_seats is None:
            self.booked_seats = 0

        if self.booked_seats > self.total_seats:
            frappe.throw(
                f"Booked Seats ({self.booked_seats}) cannot exceed Total Seats ({self.total_seats})."
            )

        self.available_seats = self.total_seats - self.booked_seats

    def validate_driver_eligibility(self):
        driver_doc = frappe.get_doc("Driver", self.driver)
        travel_date = get_datetime(self.departure_time).date()

        if not driver_doc.is_eligible_for_schedule(travel_date):
            frappe.throw(
                f"Driver {driver_doc.driver_name} ({self.driver}) is not eligible "
                f"for this schedule — check status and license expiry."
            )

    def validate_conductor_eligibility(self):
        conductor_doc = frappe.get_doc("Conductor", self.conductor)
        if not conductor_doc.is_eligible_for_schedule():
            frappe.throw(
                f"Conductor {conductor_doc.conductor_name} ({self.conductor}) is "
                f"not Active and cannot be assigned to this schedule."
            )

    def validate_bus_not_double_booked(self):
        """Prevent the same Bus being assigned to two schedules whose
        departure/arrival windows overlap."""
        overlapping = frappe.db.sql(
            """
            SELECT name FROM `tabSchedule`
            WHERE bus = %(bus)s
              AND name != %(name)s
              AND status NOT IN ('Cancelled')
              AND departure_time < %(arrival_time)s
              AND arrival_time > %(departure_time)s
            """,
            {
                "bus": self.bus,
                "name": self.name or "New Schedule",
                "departure_time": self.departure_time,
                "arrival_time": self.arrival_time,
            },
            as_dict=True,
        )
        if overlapping:
            frappe.throw(
                f"Bus {self.bus} is already assigned to Schedule "
                f"{overlapping[0].name} during an overlapping time window."
            )

    def increase_booked_seats(self, count):
        """Called by Booking (before_submit) when seats are reserved.

        Uses for_update=True instead of self.reload() — reload-then-save has
        no row lock, so two concurrent submits can both reload with stale
        availability, both pass the check, and both save, silently pushing
        available_seats negative. for_update takes a real row lock: a second
        concurrent call blocks here until the first commits, then reads the
        true post-commit count."""
        locked = frappe.get_doc("Schedule", self.name, for_update=True)
        if locked.available_seats < count:
            frappe.throw(f"Only {locked.available_seats} seat(s) available on {self.name}.")
        locked.booked_seats += count
        locked.available_seats -= count
        locked.save(ignore_permissions=True)
        self.booked_seats = locked.booked_seats
        self.available_seats = locked.available_seats

    def decrease_booked_seats(self, count):
        """Called by Booking (on_cancel) when seats are released."""
        locked = frappe.get_doc("Schedule", self.name, for_update=True)
        locked.booked_seats = max(0, locked.booked_seats - count)
        locked.available_seats = locked.total_seats - locked.booked_seats
        locked.save(ignore_permissions=True)
        self.booked_seats = locked.booked_seats
        self.available_seats = locked.available_seats
