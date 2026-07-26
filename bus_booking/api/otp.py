import frappe
from frappe import _

from bus_booking import otp as otp_engine


@frappe.whitelist()
def request_otp(phone):
    """Send a fresh OTP to `phone` for booking verification."""
    if frappe.session.user == "Guest":
        frappe.throw(_("Please log in."), frappe.PermissionError)

    result = otp_engine.generate_and_send_otp(phone, purpose="Booking")

    return {
        "success": True,
        "message": _("OTP sent."),
        "data": result,
    }


@frappe.whitelist()
def verify_otp(phone, otp):
    """Verify an OTP code for `phone`. On success, the linked Passenger
    (if any) is marked phone_verified so future bookings skip this step."""
    if frappe.session.user == "Guest":
        frappe.throw(_("Please log in."), frappe.PermissionError)

    otp_engine.verify_otp(phone, otp, purpose="Booking")

    return {
        "success": True,
        "message": _("Phone number verified."),
        "data": {"phone": phone, "verified": True},
    }


@frappe.whitelist()
def get_verification_status(phone):
    """Check whether `phone` is already verified, so the frontend can skip
    the OTP step for a returning verified passenger."""
    return {
        "success": True,
        "message": "",
        "data": {"verified": otp_engine.is_phone_verified(phone)},
    }
