import frappe
from frappe import _

from bus_booking.api.auth import get_session_phone


@frappe.whitelist()
def get_my_passenger():
    """Return the Passenger record linked to the current session user, or None."""
    if frappe.session.user == "Guest":
        frappe.throw(_("Please log in."), frappe.PermissionError)

    name = frappe.db.get_value("Passenger", {"linked_user": frappe.session.user}, "name")
    if not name:
        return {"success": True, "message": "", "data": None}

    passenger = frappe.get_doc("Passenger", name)
    return {
        "success": True,
        "message": "",
        "data": {
            "name": passenger.name,
            "first_name": passenger.first_name,
            "last_name": passenger.last_name,
            "full_name": passenger.full_name,
            "phone": passenger.phone,
            "email": passenger.email,
            "gender": passenger.gender,
            "dob": passenger.dob,
        },
    }


@frappe.whitelist()
def create_passenger_profile(first_name, phone, last_name=None, email=None, gender=None, dob=None):
    """Create and link a Passenger to the current session user. One Passenger
    per User, enforced here since the doctype has no unique constraint on
    linked_user."""
    if frappe.session.user == "Guest":
        frappe.throw(_("Please log in."), frappe.PermissionError)

    if frappe.db.get_value("Passenger", {"linked_user": frappe.session.user}, "name"):
        frappe.throw(_("A Passenger profile already exists for this account."))

    # phone_verified reflects the OTP that authenticated *this session* —
    # only trustworthy if the Passenger's phone is actually that same
    # number, never whatever the client happened to submit in the form.
    verified_phone = get_session_phone()
    if verified_phone and phone != verified_phone:
        frappe.throw(_("Phone number does not match the number verified at login."))

    passenger = frappe.get_doc(
        {
            "doctype": "Passenger",
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
            "email": email,
            "gender": gender,
            "dob": dob,
            "linked_user": frappe.session.user,
            "phone_verified": 1 if verified_phone else 0,
        }
    )
    passenger.insert()

    return {
        "success": True,
        "message": _("Profile created."),
        "data": {"name": passenger.name, "full_name": passenger.full_name},
    }
