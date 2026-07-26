import threading

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_to_date, now_datetime

from bus_booking import seat_lock


class TestSeatConcurrency(FrappeTestCase):
    """Proves the Seat Hold mechanism (bus_booking.seat_lock) actually
    prevents double-booking a seat — both the deterministic case (nothing
    checked at all, so even two back-to-back calls collide) and the genuine
    timing race (two requests interleaved mid check-then-write)."""

    def setUp(self):
        self.bus_type = frappe.get_doc(
            {"doctype": "Bus Type", "bus_type_name": "Concurrency Test Bus Type"}
        ).insert()
        self.bus = frappe.get_doc(
            {
                "doctype": "Bus",
                "bus_name": "Concurrency Test Bus",
                "registration_number": "TS-CONC-0001",
                "bus_type": self.bus_type.name,
                "capacity": 10,
            }
        ).insert()
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Concurrency Test Source", "city": "Hyderabad"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Concurrency Test Dest", "city": "Chennai"}
        ).insert()
        self.route = frappe.get_doc(
            {
                "doctype": "Route",
                "route_name": "Concurrency Test Route",
                "source": self.source.name,
                "destination": self.destination.name,
                "distance": 630,
                "duration": 10 * 3600,
            }
        ).insert()
        self.driver = frappe.get_doc(
            {
                "doctype": "Driver",
                "employee_id": "TEST-CONC-DRV-001",
                "driver_name": "Concurrency Test Driver",
                "phone": "9876800001",
                "license_number": "TEST-CONC-LIC-001",
                "license_expiry_date": add_days(frappe.utils.today(), 365),
                "status": "Active",
            }
        ).insert()
        self.conductor = frappe.get_doc(
            {
                "doctype": "Conductor",
                "employee_id": "TEST-CONC-CON-001",
                "conductor_name": "Concurrency Test Conductor",
                "phone": "9876800002",
                "status": "Active",
            }
        ).insert()
        self.schedule = frappe.get_doc(
            {
                "doctype": "Schedule",
                "bus": self.bus.name,
                "route": self.route.name,
                "departure_time": add_to_date(now_datetime(), days=2),
                "arrival_time": add_to_date(now_datetime(), days=2, hours=10),
                "fare": 1200,
                "driver": self.driver.name,
                "conductor": self.conductor.name,
            }
        ).insert()

    def tearDown(self):
        frappe.db.rollback()

    def _new_booking(self, seat_number, hold_token):
        """Build an unsaved Draft Booking with an explicit hold_token, so two
        "different callers" can be simulated within a single test process
        without juggling frappe.session.user."""
        passenger = frappe.get_doc(
            {
                "doctype": "Passenger",
                "first_name": "Concurrency",
                "last_name": f"Tester {hold_token}",
                "phone": f"98{abs(hash(hold_token)) % 100000000:08d}",
            }
        ).insert()
        return frappe.get_doc(
            {
                "doctype": "Booking",
                "passenger": passenger.name,
                "schedule": self.schedule.name,
                "hold_token": hold_token,
                "seats": [{"seat_number": seat_number, "passenger_name": "Test Passenger", "fare": 1200}],
            }
        )

    def test_double_booking_of_same_seat_is_blocked(self):
        """The bug this whole mechanism exists to fix: previously nothing
        checked whether a seat_number on a Schedule was already taken by
        another Booking, so this was reproducible with two plain sequential
        calls — no timing/threading needed."""
        booking_a = self._new_booking("A1", "guest:holder-a")
        booking_a.insert()
        booking_a.submit()

        booking_b = self._new_booking("A1", "guest:holder-b")
        booking_b.insert()
        with self.assertRaises(frappe.ValidationError):
            booking_b.submit()

        # and the seat map reflects exactly one booking, not two
        state = seat_lock.get_seat_state(self.schedule.name)
        self.assertEqual(state["A1"]["status"], "Converted")

    def test_second_hold_on_same_seat_by_different_holder_is_rejected(self):
        seat_lock.claim_seat(self.schedule.name, "B2", "guest:holder-a", status="Held")
        with self.assertRaises(frappe.ValidationError):
            seat_lock.claim_seat(self.schedule.name, "B2", "guest:holder-b", status="Held")

    def test_expired_hold_can_be_taken_over(self):
        seat_lock.claim_seat(self.schedule.name, "C3", "guest:holder-a", status="Held", minutes=-1)
        # holder-a's hold already lapsed — a different holder should be able to claim it
        doc = seat_lock.claim_seat(self.schedule.name, "C3", "guest:holder-b", status="Held", minutes=5)
        self.assertEqual(doc.held_by, "guest:holder-b")

    def test_concurrent_claims_on_same_seat_exactly_one_wins(self):
        """The genuine timing race: N threads, each with its own DB
        connection (MariaDB connections aren't thread-shareable), all try to
        claim the same seat at the same instant. The mutex is a DB unique
        constraint (Seat Hold.schedule_seat), not a Python-level check, so
        this must hold even though the threads are genuinely concurrent."""
        frappe.db.commit()  # fixtures must be visible to the worker threads' own connections

        site = frappe.local.site
        seat_number = "D4"
        holders = [f"guest:race-{i}" for i in range(12)]
        results = {}
        results_lock = threading.Lock()
        start_barrier = threading.Barrier(len(holders))

        def worker(holder):
            frappe.init(site=site)
            frappe.connect()
            frappe.set_user("Administrator")
            try:
                start_barrier.wait(timeout=5)
                seat_lock.claim_seat(self.schedule.name, seat_number, holder, status="Held")
                frappe.db.commit()
                outcome = "won"
            except Exception:
                frappe.db.rollback()
                outcome = "lost"
            finally:
                frappe.destroy()
            with results_lock:
                results[holder] = outcome

        threads = [threading.Thread(target=worker, args=(h,)) for h in holders]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        winners = [h for h, outcome in results.items() if outcome == "won"]
        self.assertEqual(
            len(winners), 1, f"expected exactly 1 winner, got {winners} (results={results})"
        )

        # This test committed (fixtures + the winning claim) on separate
        # connections, so the normal rollback-based tearDown won't remove
        # any of it — clean up explicitly instead, in FK-safe order.
        frappe.db.delete("Seat Hold", {"schedule": self.schedule.name})
        frappe.delete_doc("Schedule", self.schedule.name, force=True, ignore_permissions=True)
        frappe.delete_doc("Bus", self.bus.name, force=True, ignore_permissions=True)
        frappe.delete_doc("Bus Type", self.bus_type.name, force=True, ignore_permissions=True)
        frappe.delete_doc("Route", self.route.name, force=True, ignore_permissions=True)
        frappe.delete_doc("Bus Stop", self.source.name, force=True, ignore_permissions=True)
        frappe.delete_doc("Bus Stop", self.destination.name, force=True, ignore_permissions=True)
        frappe.delete_doc("Driver", self.driver.name, force=True, ignore_permissions=True)
        frappe.delete_doc("Conductor", self.conductor.name, force=True, ignore_permissions=True)
        frappe.db.commit()
