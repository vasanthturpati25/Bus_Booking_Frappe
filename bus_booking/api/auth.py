"""Passwordless phone+OTP login for customers.

Replaces username/password login for the booking portal entirely — there is
no signup form. The first successful OTP verification for a phone number
creates its User (and, going forward, drives phone_verified on any linked
Passenger) implicitly.

Sessions are created via LoginManager.login_as(), the exact same
post_login() path a normal password login goes through (see frappe.auth) —
this call just skips password verification, it doesn't reimplement session
setup. Being on the well-exercised login path (rather than a hand-rolled
one) is deliberate: the framework's session/CSRF handling around a fresh
login is trusted machinery that ad-hoc code shouldn't try to duplicate.
"""

import frappe
from frappe import _

from bus_booking import otp as otp_engine

PORTAL_EMAIL_DOMAIN = "phone.bus-booking.local"


def _email_for_phone(phone):
    return f"{phone}@{PORTAL_EMAIL_DOMAIN}"


def get_session_phone():
    """Return the phone number the current session logged in with, if this
    is one of our own OTP-created portal accounts — None for anything else
    (Guest, Administrator, a desk/System User browsing the portal, etc.)."""
    user = frappe.session.user
    suffix = f"@{PORTAL_EMAIL_DOMAIN}"
    if user.endswith(suffix):
        return user[: -len(suffix)]
    return None


def _is_portal_account(user):
    """Refuse to ever resolve OTP login to a privileged account. A Passenger
    can end up with linked_user pointing at a staff account by data-entry
    accident (desk users are not prevented from setting it); OTP login must
    never be a path to signing in as that account."""
    if user in ("Administrator", "Guest"):
        return False
    return not frappe.db.exists("Has Role", {"parent": user, "role": "System Manager"})


def _find_or_create_user(phone):
    """Return the User docname for `phone`, creating one (and linking any
    existing phone-matched Passenger to it) if this is a first-time login."""
    passenger_name = frappe.db.get_value("Passenger", {"phone": phone}, "name")
    if passenger_name:
        linked_user = frappe.db.get_value("Passenger", passenger_name, "linked_user")
        if linked_user and frappe.db.exists("User", linked_user) and _is_portal_account(linked_user):
            return linked_user

    email = _email_for_phone(phone)
    if not frappe.db.exists("User", email):
        user = frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": "Customer",
                "send_welcome_email": 0,
                "user_type": "Website User",
                "roles": [{"role": "Customer"}],
            }
        )
        user.flags.ignore_permissions = True
        user.insert(ignore_permissions=True)

    if passenger_name:
        frappe.db.set_value("Passenger", passenger_name, "linked_user", email)

    return email


@frappe.whitelist(allow_guest=True)
def request_login_otp(phone):
    """Send a login OTP to `phone`. No signup step — works the same
    whether this phone has ever logged in before or not."""
    result = otp_engine.generate_and_send_otp(phone, purpose="Login")

    return {
        "success": True,
        "message": _("OTP sent."),
        "data": result,
    }


@frappe.whitelist(allow_guest=True)
def verify_login_otp(phone, otp):
    """Verify the OTP and log the caller in as the User for this phone,
    creating that User (and marking any linked Passenger phone_verified)
    on first login."""
    otp_engine.verify_otp(phone, otp, purpose="Login")

    user = _find_or_create_user(phone)
    frappe.local.login_manager.login_as(user)

    has_profile = bool(frappe.db.get_value("Passenger", {"linked_user": user}, "name"))

    return {
        "success": True,
        "message": _("Logged in."),
        "data": {"has_profile": has_profile},
    }
