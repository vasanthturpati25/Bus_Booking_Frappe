"""Phone OTP verification engine.

Mirrors the shape of bus_booking.seat_lock: a single place that owns the
OTP lifecycle (generate, send, verify), with the Phone OTP doctype as the
durable state and a DB row lock (for_update) as the concurrency guard on
verify, instead of a Python-level check-then-act race.

`send_sms` is the one function a real deployment needs to wire up. Until
MSG91 credentials are configured (site_config "msg91_auth_key" /
"msg91_sender_id"), it falls back to logging the OTP server-side and
returning it in the response — obviously only acceptable for local
development, never once real credentials are set.
"""

import hashlib
import random

import frappe
from frappe import _
from frappe.utils import add_to_date, now_datetime

OTP_LENGTH = 6
OTP_VALID_MINUTES = 5
MIN_RESEND_GAP_SECONDS = 30
MAX_ATTEMPTS = 5


def _hash_otp(phone, code):
    return hashlib.sha256(f"{phone}:{code}".encode()).hexdigest()


def _generate_code():
    return "".join(random.choices("0123456789", k=OTP_LENGTH))


def generate_and_send_otp(phone, purpose="Booking"):
    """Create a new OTP for `phone` and send it. Returns a dict describing
    what happened — including the plaintext OTP itself, but ONLY when no
    real SMS provider is configured (dev fallback, see send_sms)."""
    last = frappe.get_all(
        "Phone OTP",
        filters={"phone": phone, "purpose": purpose},
        fields=["name", "generated_at"],
        order_by="generated_at desc",
        limit=1,
    )
    if last:
        elapsed = (now_datetime() - last[0].generated_at).total_seconds()
        if elapsed < MIN_RESEND_GAP_SECONDS:
            frappe.throw(
                _("Please wait {0} seconds before requesting another OTP.").format(
                    int(MIN_RESEND_GAP_SECONDS - elapsed)
                )
            )

    code = _generate_code()
    now = now_datetime()

    doc = frappe.get_doc(
        {
            "doctype": "Phone OTP",
            "phone": phone,
            "purpose": purpose,
            "otp_hash": _hash_otp(phone, code),
            "attempts": 0,
            "verified": 0,
            "generated_at": now,
            "expires_at": add_to_date(now, minutes=OTP_VALID_MINUTES),
        }
    )
    doc.insert(ignore_permissions=True)

    send_result = send_sms(phone, code)

    return {
        "sent": True,
        "valid_minutes": OTP_VALID_MINUTES,
        # Only present in dev-fallback mode — see send_sms.
        "dev_otp": send_result.get("dev_otp"),
    }


def verify_otp(phone, code, purpose="Booking"):
    """Verify `code` against the most recent unverified OTP for `phone`.
    Raises frappe.ValidationError on any failure. On success, also flips
    phone_verified on any Passenger record(s) with this phone number."""
    rows = frappe.get_all(
        "Phone OTP",
        filters={"phone": phone, "purpose": purpose, "verified": 0},
        order_by="generated_at desc",
        limit=1,
        pluck="name",
    )
    if not rows:
        frappe.throw(_("No OTP request found for this number. Please request a new OTP."))

    doc = frappe.get_doc("Phone OTP", rows[0], for_update=True)

    if now_datetime() > doc.expires_at:
        frappe.throw(_("This OTP has expired. Please request a new one."))

    if doc.attempts >= MAX_ATTEMPTS:
        frappe.throw(_("Too many incorrect attempts. Please request a new OTP."))

    if doc.otp_hash != _hash_otp(phone, code):
        doc.attempts += 1
        doc.save(ignore_permissions=True)
        remaining = MAX_ATTEMPTS - doc.attempts
        frappe.throw(_("Incorrect OTP. {0} attempt(s) remaining.").format(remaining))

    doc.verified = 1
    doc.verified_at = now_datetime()
    doc.save(ignore_permissions=True)

    for passenger_name in frappe.get_all("Passenger", filters={"phone": phone}, pluck="name"):
        frappe.db.set_value("Passenger", passenger_name, "phone_verified", 1)

    return True


def is_phone_verified(phone):
    return bool(frappe.db.get_value("Passenger", {"phone": phone}, "phone_verified"))


def send_sms(phone, code):
    """Send `code` to `phone` via MSG91. Falls back to logging the OTP
    server-side (and returning it) if no MSG91 auth key is configured in
    site_config.json yet — replace nothing else once real credentials are
    added, this function is the only integration point."""
    auth_key = frappe.conf.get("msg91_auth_key")

    if not auth_key:
        frappe.logger("bus_booking.otp").info(f"[DEV MODE] OTP for {phone}: {code}")
        return {"dev_otp": code}

    import requests

    sender_id = frappe.conf.get("msg91_sender_id", "BUSBKG")
    response = requests.get(
        "https://api.msg91.com/api/v5/otp",
        params={
            "otp": code,
            "mobile": phone,
            "authkey": auth_key,
            "sender": sender_id,
            "message": f"Your Bus Booking verification code is {code}. Valid for {OTP_VALID_MINUTES} minutes.",
        },
        timeout=10,
    )
    response.raise_for_status()
    return {}
