from bus_booking import seat_lock


def expire_seat_holds():
    """Scheduled (cron) entry point — see hooks.scheduler_events.
    Flips lapsed Held Seat Hold rows to Expired. See
    seat_lock.expire_stale_holds for why this is state hygiene, not the
    thing that actually gates seat availability."""
    seat_lock.expire_stale_holds()
