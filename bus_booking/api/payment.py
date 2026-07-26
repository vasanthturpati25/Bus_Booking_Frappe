import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from bus_booking import razorpay_gateway


@frappe.whitelist()
def create_payment(booking, payment_method, amount, transaction_id=None):
    """Record a Payment attempt against a Booking. This does NOT talk to an
    actual payment gateway — that integration (Razorpay/Stripe/etc.) is a
    separate concern layered on top of this endpoint in a later phase.
    For now this assumes the gateway call already happened client-side or
    via a webhook, and this endpoint just records the outcome."""
    payment = frappe.get_doc(
        {
            "doctype": "Payment",
            "booking": booking,
            "payment_method": payment_method,
            "transaction_id": transaction_id,
            "amount": amount,
            "payment_status": "Pending",
        }
    )
    payment.insert()

    return {
        "success": True,
        "message": _("Payment record created."),
        "data": {"name": payment.name, "payment_status": payment.payment_status},
    }


@frappe.whitelist()
def verify_payment(name, payment_status, transaction_id=None):
    """Mark a Payment as Success or Failed (e.g. called from a payment
    gateway webhook handler) and submit it, which syncs the Booking status."""
    if payment_status not in ("Success", "Failed"):
        frappe.throw(_("payment_status must be 'Success' or 'Failed'."))

    payment = frappe.get_doc("Payment", name)

    if payment.docstatus != 0:
        frappe.throw(_("This Payment has already been submitted."))

    if transaction_id:
        payment.transaction_id = transaction_id

    payment.payment_status = payment_status
    payment.save()
    payment.submit()

    return {
        "success": True,
        "message": _("Payment marked as {0}.").format(payment_status),
        "data": {"name": payment.name, "payment_status": payment.payment_status},
    }


@frappe.whitelist()
def refund_payment(name, reason=None):
    """Mark a successful Payment as Refunded. Does not itself trigger a
    gateway-side refund call — that integration is out of scope here."""
    payment = frappe.get_doc("Payment", name)

    if payment.payment_status != "Success":
        frappe.throw(_("Only a successful Payment can be refunded."))

    if reason:
        payment.add_comment("Comment", text=f"Refund reason: {reason}")

    frappe.db.set_value("Payment", payment.name, "payment_status", "Refunded")

    return {
        "success": True,
        "message": _("Payment marked as Refunded."),
        "data": {"name": payment.name, "payment_status": "Refunded"},
    }


@frappe.whitelist()
def get_payment_history(booking=None):
    """List Payment attempts, optionally filtered to a single Booking."""
    filters = {}
    if booking:
        filters["booking"] = booking

    payments = frappe.get_list(
        "Payment",
        filters=filters,
        fields=["name", "booking", "payment_method", "amount", "payment_status", "payment_date"],
        order_by="payment_date desc",
    )

    return {"success": True, "message": "", "data": payments}


@frappe.whitelist()
@rate_limit(limit=10, seconds=60 * 60)
def create_razorpay_order(booking):
    """Create a Razorpay Order for `booking` plus a matching local Payment
    record (Pending). Returns what the client needs to open Razorpay
    Checkout. Requires razorpay_key_id/razorpay_key_secret to be
    configured — see bus_booking.razorpay_gateway."""
    if not razorpay_gateway.is_configured():
        frappe.throw(_("Razorpay is not configured on this site."))

    booking_doc = frappe.get_doc("Booking", booking)
    frappe.has_permission("Booking", doc=booking_doc, throw=True)

    if booking_doc.status not in ("Confirmed", "Pending Payment"):
        frappe.throw(_("This booking is not awaiting payment."))

    # Create the Razorpay order first — its id doubles as this Payment's
    # transaction_id (Payment.validate_transaction_id requires one for any
    # non-Cash method) until it's overwritten by the actual payment_id on
    # success.
    order = razorpay_gateway.create_order(booking_doc.amount, receipt=booking_doc.name)

    payment = frappe.get_doc(
        {
            "doctype": "Payment",
            "booking": booking_doc.name,
            "payment_method": "Razorpay",
            "amount": booking_doc.amount,
            "payment_status": "Pending",
            "transaction_id": order["id"],
            "gateway_order_id": order["id"],
        }
    )
    payment.insert()

    return {
        "success": True,
        "message": "",
        "data": {
            "payment_name": payment.name,
            "order_id": order["id"],
            "amount": order["amount"],
            "currency": order["currency"],
            "key_id": frappe.conf.get("razorpay_key_id"),
        },
    }


@frappe.whitelist()
@rate_limit(limit=20, seconds=60 * 60)
def verify_razorpay_payment(payment_name, razorpay_order_id, razorpay_payment_id, razorpay_signature):
    """Verify the signature Razorpay Checkout's client-side `handler`
    receives, then mark the Payment as Success via the existing
    verify_payment flow (which syncs the Booking status)."""
    payment = frappe.get_doc("Payment", payment_name)
    frappe.has_permission("Payment", doc=payment, throw=True)

    if payment.gateway_order_id != razorpay_order_id:
        frappe.throw(_("Order ID mismatch."))

    if payment.docstatus != 0:
        return {
            "success": True,
            "message": _("Payment already verified."),
            "data": {"name": payment.name, "payment_status": payment.payment_status},
        }

    if not razorpay_gateway.verify_payment_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
        frappe.throw(_("Payment signature verification failed."))

    return verify_payment(payment_name, "Success", transaction_id=razorpay_payment_id)


@frappe.whitelist(allow_guest=True)
def razorpay_webhook():
    """Server-to-server webhook Razorpay calls on payment events — covers
    the case where the customer's browser closes before the client-side
    handler in verify_razorpay_payment runs. Signature failures and
    unresolvable payloads are permanent (retrying won't help) so those
    return 2xx; unexpected errors return 500 so Razorpay's own retry
    schedule can paper over transient issues on our end."""
    raw_body = frappe.request.get_data()
    signature = frappe.request.headers.get("X-Razorpay-Signature")

    if not razorpay_gateway.verify_webhook_signature(raw_body, signature):
        frappe.local.response.http_status_code = 400
        return {"success": False, "message": "Invalid signature"}

    # The HMAC check above *is* the authentication for this endpoint —
    # Razorpay calls it server-to-server with no session cookie, so we
    # elevate to Administrator to actually write the Payment/Ticket
    # (Guest has no create/submit permission on either doctype).
    frappe.set_user("Administrator")

    try:
        payload = frappe.parse_json(raw_body.decode())
        event = payload.get("event")
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment_id = entity.get("id")

        if not order_id or event not in ("payment.captured", "payment.failed"):
            return {"success": True, "message": "Ignored"}

        payment_name = frappe.db.get_value("Payment", {"gateway_order_id": order_id}, "name")
        if not payment_name:
            frappe.logger("bus_booking.razorpay").warning(f"Webhook for unknown order {order_id}")
            return {"success": True, "message": "Ignored (unknown order)"}

        payment_doc = frappe.get_doc("Payment", payment_name)
        if payment_doc.docstatus != 0:
            return {"success": True, "message": "Already resolved"}

        if event == "payment.captured":
            verify_payment(payment_name, "Success", transaction_id=payment_id)
            if not frappe.db.get_value("Ticket", {"booking": payment_doc.booking}, "name"):
                from bus_booking.api.ticket import issue_ticket

                issue_ticket(payment_doc.booking)
        else:
            verify_payment(payment_name, "Failed", transaction_id=payment_id)

        return {"success": True, "message": "Processed"}
    except Exception:
        frappe.log_error(title="Razorpay webhook error")
        frappe.local.response.http_status_code = 500
        return {"success": False, "message": "Internal error"}
