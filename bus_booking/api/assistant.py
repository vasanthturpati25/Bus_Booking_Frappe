"""OpenAI-backed automation: a public support chatbot, a natural-language
trip search, and a staff-only ops digest. All three share
bus_booking.ai.openai_client and degrade to a plain "not configured yet"
response (never a stack trace) when no openai_api_key is set."""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import today

from bus_booking.ai import openai_client
from bus_booking.api.booking import get_booking_history


def _not_configured():
    return {"success": False, "message": _("AI features aren't configured on this site yet."), "data": None}

SUPPORT_SYSTEM_PROMPT = (
    "You are the support assistant for Bus Booking, an Indian intercity bus ticketing website. "
    "Answer questions about searching routes, selecting seats, phone-OTP login, and payments. "
    "Cancellation policy: a Confirmed booking can be cancelled from My Bookings any time before "
    "departure; refunds go back to the original payment method within 5-7 business days. "
    "Be concise and friendly, and say when you don't know something rather than guessing. "
    "If the user asks about their own bookings or booking status, use the get_my_recent_bookings "
    "tool when it's available to you."
)

MY_BOOKINGS_TOOL = {
    "type": "function",
    "function": {
        "name": "get_my_recent_bookings",
        "description": "Get the current logged-in user's recent bus bookings: status, schedule, and amount.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=30, seconds=60 * 60)
def chat(message, history=None):
    """One turn of the support chatbot. `history` is the prior turns as
    sent back by the previous call's `data.history` — kept client-side,
    nothing is persisted server-side."""
    if not openai_client.is_configured():
        return _not_configured()

    history = frappe.parse_json(history) if isinstance(history, str) else (history or [])
    history = [row for row in history if row.get("role") in ("user", "assistant") and row.get("content")][-10:]

    messages = [{"role": "system", "content": SUPPORT_SYSTEM_PROMPT}, *history, {"role": "user", "content": message}]

    tools = [MY_BOOKINGS_TOOL] if frappe.session.user != "Guest" else None
    reply = openai_client.chat(messages, tools=tools)

    if reply.get("tool_calls"):
        messages.append(reply)
        for call in reply["tool_calls"]:
            if call["function"]["name"] == "get_my_recent_bookings":
                result = get_booking_history()["data"]
            else:
                result = []
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": frappe.as_json(result)})
        reply = openai_client.chat(messages)

    new_history = [*history, {"role": "user", "content": message}, {"role": "assistant", "content": reply.get("content", "")}]

    return {
        "success": True,
        "message": "",
        "data": {"reply": reply.get("content", ""), "history": new_history[-10:]},
    }


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=30, seconds=60 * 60)
def parse_search_query(query):
    """Turn free text like 'AC bus from Chennai to Bangalore this Friday'
    into {source, destination, date} — Bus Stop docnames + an ISO date —
    ready to plug straight into the existing /booking/results route.
    Never trusts the model's picks blindly: both stops are validated
    against real, active Bus Stop records before being returned."""
    if not openai_client.is_configured():
        return _not_configured()

    bus_stops = frappe.get_all("Bus Stop", filters={"is_active": 1}, fields=["name", "stop_name", "city"])
    if not bus_stops:
        return {"success": True, "message": "", "data": {"source": None, "destination": None, "date": None}}

    stop_lines = "\n".join(f"{s.name}: {s.stop_name}, {s.city}" for s in bus_stops)
    system_prompt = (
        f"You extract a bus trip search from free text. Today's date is {today()}. "
        "Pick source and destination ONLY from this list of stops (respond with the ID before the colon, "
        f"never the city name itself):\n{stop_lines}\n"
        "Resolve relative dates (e.g. 'tomorrow', 'this Friday') to YYYY-MM-DD using today's date. "
        "If you can't confidently resolve a field, use null for it. "
        'Respond with ONLY a JSON object shaped like '
        '{"source": "<stop ID or null>", "destination": "<stop ID or null>", "date": "<YYYY-MM-DD or null>"}.'
    )
    messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": query}]
    reply = openai_client.chat(messages, response_format={"type": "json_object"})

    try:
        parsed = frappe.parse_json(reply.get("content") or "{}")
    except Exception:
        parsed = {}

    labels = {s.name: f"{s.stop_name} ({s.city})" for s in bus_stops}
    source = parsed.get("source") if parsed.get("source") in labels else None
    destination = parsed.get("destination") if parsed.get("destination") in labels else None

    return {
        "success": True,
        "message": "",
        "data": {
            "source": source,
            "source_label": labels.get(source),
            "destination": destination,
            "destination_label": labels.get(destination),
            "date": parsed.get("date") or None,
        },
    }


@frappe.whitelist()
def generate_ops_summary(date=None):
    """Staff-only: a natural-language digest of one day's bookings/revenue
    plus up to 3 flagged anomalies, computed from real aggregates (never
    raw PII) and handed to OpenAI to phrase — the numbers themselves are
    always ours, never invented by the model."""
    if not set(frappe.get_roles()) & {"System Manager", "Operator"}:
        frappe.throw(_("Not permitted."), frappe.PermissionError)

    if not openai_client.is_configured():
        return _not_configured()

    date = date or today()
    day_start, day_end = f"{date} 00:00:00", f"{date} 23:59:59"

    bookings = frappe.get_all("Booking", filters={"booking_date": ["between", [day_start, day_end]]}, fields=["status"])
    payments = frappe.get_all(
        "Payment", filters={"payment_date": ["between", [day_start, day_end]]}, fields=["payment_status", "amount"]
    )

    total_payment_attempts = len(payments)
    failed_payments = len([p for p in payments if p.payment_status == "Failed"])

    top_routes = frappe.db.sql(
        """
        select r.route_name, count(*) as bookings
        from `tabBooking` b
        join `tabSchedule` s on s.name = b.schedule
        join `tabRoute` r on r.name = s.route
        where b.booking_date between %(start)s and %(end)s
        group by r.route_name
        order by bookings desc
        limit 3
        """,
        {"start": day_start, "end": day_end},
        as_dict=True,
    )

    stats = {
        "date": date,
        "total_bookings": len(bookings),
        "confirmed_bookings": len([b for b in bookings if b.status == "Confirmed"]),
        "cancelled_bookings": len([b for b in bookings if b.status == "Cancelled"]),
        "revenue": sum(p.amount for p in payments if p.payment_status == "Success"),
        "failed_payment_rate_pct": round(failed_payments / total_payment_attempts * 100, 1)
        if total_payment_attempts
        else 0,
        "top_routes": top_routes,
    }

    messages = [
        {
            "role": "system",
            "content": (
                "You are an operations analyst for a bus ticketing company. Given a JSON snapshot of one "
                "day's booking stats, write a short (4-6 sentence) plain-English digest for a manager, then "
                "list up to 3 flagged anomalies (e.g. an unusually high cancellation or payment-failure rate) "
                "as bullet points — say so briefly if nothing looks anomalous. Only use the numbers given; "
                "never invent figures that aren't in the data."
            ),
        },
        {"role": "user", "content": frappe.as_json(stats)},
    ]
    reply = openai_client.chat(messages)

    return {"success": True, "message": "", "data": {"stats": stats, "summary": reply.get("content", "")}}
