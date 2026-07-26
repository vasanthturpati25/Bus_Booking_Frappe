"""Razorpay payment gateway integration.

Mirrors the shape of bus_booking.otp: a single place that owns the
gateway lifecycle (order creation, payment-signature verification,
webhook-signature verification), talking to Razorpay's REST API directly
via `requests` rather than pulling in the razorpay SDK as a dependency.

Until `razorpay_key_id` / `razorpay_key_secret` are configured in
site_config.json, `is_configured()` returns False and
bus_booking.api.payment falls back to the existing Simulate Success/
Failure flow — obviously only acceptable for local development, never
once real credentials are set.
"""

import hashlib
import hmac

import frappe
from frappe import _

RAZORPAY_API_BASE = "https://api.razorpay.com/v1"


def is_configured():
    return bool(frappe.conf.get("razorpay_key_id") and frappe.conf.get("razorpay_key_secret"))


def _auth():
    return (frappe.conf.get("razorpay_key_id"), frappe.conf.get("razorpay_key_secret"))


def create_order(amount, receipt):
    """Create a Razorpay Order for `amount` (in rupees) against `receipt`
    (our Payment docname). Returns the Razorpay order dict."""
    import requests

    response = requests.post(
        f"{RAZORPAY_API_BASE}/orders",
        auth=_auth(),
        json={
            "amount": round(float(amount) * 100),
            "currency": "INR",
            "receipt": receipt,
        },
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def verify_payment_signature(order_id, payment_id, signature):
    """Verify the signature Razorpay Checkout's client-side `handler`
    receives on success. See Razorpay docs: signature is
    HMAC-SHA256(order_id + "|" + payment_id, key_secret)."""
    key_secret = frappe.conf.get("razorpay_key_secret")
    expected = hmac.new(
        key_secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def verify_webhook_signature(raw_body, signature):
    """Verify the X-Razorpay-Signature header on an incoming webhook call
    against the configured webhook secret (set separately from the API
    key/secret in the Razorpay dashboard)."""
    webhook_secret = frappe.conf.get("razorpay_webhook_secret")
    if not webhook_secret:
        frappe.throw(_("Razorpay webhook secret is not configured."))

    expected = hmac.new(webhook_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")
