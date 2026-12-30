import unittest
from unittest.mock import patch

from cosmos_chatlog import chatlog, data_process_live_support


class ChatlogTests(unittest.TestCase):
    def test_live_support_without_render_items(self):
        cases = [
            [],
            [{"chatId": "chat-1"}],
            [{"chatId": "chat-1", "chatRender": {"result": None}}],
            [{"chatId": "chat-1", "chatRender": {"result": {"render": []}}}],
            [{"chatId": "chat-1", "chatRender": {"result": {"render": None}}}],
        ]
        for items in cases:
            with self.subTest(items=items):
                result = data_process_live_support(items)
                self.assertTrue(result.empty)
                self.assertEqual(
                    list(result.columns),
                    ["chat_id", "chatRender_result_render_type"],
                )

    def test_live_support_filters_and_deduplicates(self):
        items = [{
            "chatId": "chat-1",
            "chatRender": {"result": {"render": [
                {"type": "text"},
                {"type": "liveSupport"},
                {"type": "liveSupport"},
            ]}},
        }]
        result = data_process_live_support(items)
        self.assertEqual(result.to_dict("records"), [{
            "chat_id": "chat-1",
            "chatRender_result_render_type": "liveSupport",
        }])

    def test_chatlog_without_render_preserves_response_time(self):
        items = [{
            "chatId": "chat-1",
            "requestTime": 100,
            "chatRender": {"result": {"renderTime": 103}},
        }]
        with patch("cosmos_chatlog.read_cosmosDB", return_value=(items, [], [])):
            result = chatlog(0, 200)
        self.assertEqual(result.to_dict("records"), [{
            "chat_id": "chat-1",
            "first_response_time": 3,
            "show_live_support_window": False,
            "show_select_product_window": False,
        }])

    def test_chatlog_with_only_agent_center_data(self):
        items = [{
            "chatId": "agent-1",
            "requestTime": 100,
            "chatRender": {"result": {"renderTime": 104}},
        }]
        with patch("cosmos_chatlog.read_cosmosDB", return_value=([], [], items)):
            result = chatlog(0, 200)
        self.assertEqual(result.to_dict("records"), [{
            "chat_id": "agent-1",
            "first_response_time": 4,
            "show_live_support_window": False,
            "show_select_product_window": False,
        }])

    def test_chatlog_with_no_data_preserves_merge_columns(self):
        with patch("cosmos_chatlog.read_cosmosDB", return_value=([], [], [])):
            result = chatlog(0, 200)
        self.assertTrue(result.empty)
        self.assertEqual(set(result.columns), {
            "chat_id",
            "first_response_time",
            "show_live_support_window",
            "show_select_product_window",
        })

    def test_chatlog_preserves_window_flags_and_response_times(self):
        items = [
            {
                "chatId": "chat-1",
                "requestTime": 100,
                "chatRender": {"result": {
                    "renderTime": 103,
                    "render": [{"type": "liveSupport"}, {"type": "liveSupport"}],
                }},
            },
            {
                "chatId": "chat-2",
                "requestTime": 100,
                "chatRender": {"result": {
                    "renderTime": 105,
                    "render": [{"type": "text"}],
                }},
            },
        ]
        with patch(
            "cosmos_chatlog.read_cosmosDB",
            return_value=(items, [{"chatId": "chat-2"}], []),
        ):
            result = chatlog(0, 200)
        self.assertEqual(result.to_dict("records"), [
            {
                "chat_id": "chat-1",
                "first_response_time": 3,
                "show_live_support_window": True,
                "show_select_product_window": False,
            },
            {
                "chat_id": "chat-2",
                "first_response_time": 5,
                "show_live_support_window": False,
                "show_select_product_window": True,
            },
        ])


if __name__ == "__main__":
    unittest.main()
