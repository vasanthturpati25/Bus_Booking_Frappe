from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from bus_booking.api.assistant import chat, generate_ops_summary, parse_search_query


class TestAssistant(FrappeTestCase):
    def setUp(self):
        self.source = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test AI Source", "city": "Chennai"}
        ).insert()
        self.destination = frappe.get_doc(
            {"doctype": "Bus Stop", "stop_name": "Test AI Dest", "city": "Bangalore"}
        ).insert()

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.conf.pop("openai_api_key", None)
        frappe.db.rollback()

    def _configure_openai(self):
        frappe.conf.update({"openai_api_key": "sk-test-key"})

    def test_chat_without_api_key_returns_friendly_error(self):
        # No openai_api_key set in this test's site_config — should degrade
        # to a plain message, never raise.
        result = chat(message="How do I cancel my booking?")
        self.assertFalse(result["success"])
        self.assertIsNone(result["data"])

    @patch("bus_booking.api.assistant.openai_client.chat")
    def test_chat_returns_reply_and_history(self, mock_chat):
        self._configure_openai()
        mock_chat.return_value = {"role": "assistant", "content": "You can cancel from My Bookings."}

        result = chat(message="How do I cancel my booking?")

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["reply"], "You can cancel from My Bookings.")
        self.assertEqual(len(result["data"]["history"]), 2)

    @patch("bus_booking.api.assistant.get_booking_history")
    @patch("bus_booking.api.assistant.openai_client.chat")
    def test_chat_with_tool_call_fetches_bookings(self, mock_chat, mock_get_history):
        self._configure_openai()
        mock_get_history.return_value = {"success": True, "message": "", "data": []}
        mock_chat.side_effect = [
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {"id": "call_1", "function": {"name": "get_my_recent_bookings", "arguments": "{}"}}
                ],
            },
            {"role": "assistant", "content": "You have no recent bookings."},
        ]

        result = chat(message="What are my bookings?")

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["reply"], "You have no recent bookings.")
        self.assertEqual(mock_chat.call_count, 2)
        mock_get_history.assert_called_once()

    @patch("bus_booking.api.assistant.openai_client.chat")
    def test_parse_search_query_resolves_known_stops(self, mock_chat):
        self._configure_openai()
        mock_chat.return_value = {
            "role": "assistant",
            "content": frappe.as_json(
                {"source": self.source.name, "destination": self.destination.name, "date": "2026-08-01"}
            ),
        }

        result = parse_search_query(query="AC bus from Chennai to Bangalore on 1 Aug")

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["source"], self.source.name)
        self.assertEqual(result["data"]["destination"], self.destination.name)
        self.assertEqual(result["data"]["date"], "2026-08-01")

    @patch("bus_booking.api.assistant.openai_client.chat")
    def test_parse_search_query_rejects_hallucinated_stop(self, mock_chat):
        self._configure_openai()
        mock_chat.return_value = {
            "role": "assistant",
            "content": frappe.as_json({"source": "STOP-DOES-NOT-EXIST", "destination": self.destination.name, "date": None}),
        }

        result = parse_search_query(query="somewhere to Bangalore")

        self.assertTrue(result["success"])
        self.assertIsNone(result["data"]["source"])
        self.assertEqual(result["data"]["destination"], self.destination.name)

    def test_generate_ops_summary_blocks_unprivileged_user(self):
        frappe.set_user("Guest")
        with self.assertRaises(frappe.PermissionError):
            generate_ops_summary()
