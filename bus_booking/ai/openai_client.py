"""Thin OpenAI Chat Completions client shared by every AI feature in this
app (support chatbot, natural-language search, ops assistant).

Talks to OpenAI's REST API directly via `requests`, the same way
bus_booking.otp talks to MSG91 and bus_booking.razorpay_gateway talks to
Razorpay — no SDK dependency, one place that owns auth/timeouts/errors.

Until `openai_api_key` is configured in site_config.json, `is_configured()`
returns False and every caller in bus_booking.api.assistant shows a plain
"AI features aren't configured yet" message instead of erroring.
"""

import frappe
from frappe import _

OPENAI_API_BASE = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"


def is_configured():
    return bool(frappe.conf.get("openai_api_key"))


def chat(messages, model=None, tools=None, response_format=None, timeout=20):
    """Call the Chat Completions API and return the assistant's message
    dict (may contain "content" and/or "tool_calls"). Raises
    frappe.ValidationError with a user-facing message if no key is
    configured, or frappe.ValidationError wrapping any upstream error."""
    if not is_configured():
        frappe.throw(_("AI features aren't configured on this site yet."))

    import requests

    payload = {
        "model": model or frappe.conf.get("openai_model", DEFAULT_MODEL),
        "messages": messages,
    }
    if tools:
        payload["tools"] = tools
    if response_format:
        payload["response_format"] = response_format

    try:
        response = requests.post(
            f"{OPENAI_API_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {frappe.conf.get('openai_api_key')}"},
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.RequestException:
        frappe.log_error(title="OpenAI request failed")
        frappe.throw(_("The AI assistant is temporarily unavailable. Please try again shortly."))

    return response.json()["choices"][0]["message"]
