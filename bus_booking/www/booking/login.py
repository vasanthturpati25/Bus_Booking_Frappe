import frappe

no_cache = 1


def get_context(context):
    if frappe.session.user != "Guest":
        frappe.local.flags.redirect_location = frappe.form_dict.get("redirect-to") or "/booking"
        raise frappe.Redirect

    context.title = "Log In"
    context.redirect_to = frappe.form_dict.get("redirect-to") or "/booking"
    return context
