import json
import os
import unittest
from urllib.error import HTTPError
from unittest.mock import MagicMock, patch

import pandas as pd

from src.agent import run_agent
from src.providers import ChatClient, ProviderError


def reply(message, finish_reason="stop"):
    return {"choices": [{"message": message, "finish_reason": finish_reason}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3}}


class ProviderTests(unittest.TestCase):
    def test_missing_key_and_model(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ProviderError, "NVIDIA_API_KEY"):
                ChatClient("nvidia")
            with self.assertRaisesRegex(ProviderError, "--model"):
                ChatClient("openai")
            with self.assertRaisesRegex(ProviderError, "Unknown provider"):
                ChatClient("unknown")

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-key"})
    @patch("src.providers.urlopen")
    def test_request_uses_nvidia_endpoint(self, open_url):
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps(reply({"content": "Hello"})).encode()
        open_url.return_value = response
        client = ChatClient("nvidia")
        self.assertEqual(client.complete([{"role": "user", "content": "Hi"}])["choices"][0]["message"]["content"], "Hello")
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://integrate.api.nvidia.com/v1/chat/completions")
        self.assertEqual(json.loads(request.data)["model"], "nvidia/nemotron-3.5-lightning-30b-a3b")

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-key"})
    @patch("src.providers.urlopen")
    def test_gone_error_suggests_model_change(self, open_url):
        open_url.side_effect = HTTPError("https://example.com", 410, "Gone", {}, None)
        with self.assertRaisesRegex(ProviderError, "410.*--model"):
            ChatClient("nvidia").complete([{"role": "user", "content": "Hi"}])

    def test_tool_loop_uses_actual_result(self):
        client = MagicMock()
        client.complete.side_effect = [
            reply({"content": None, "tool_calls": [{
                "id": "call_1", "type": "function",
                "function": {"name": "run_sql", "arguments": '{"sql":"SELECT SUM(quantity*unit_price) FROM sales"}'},
            }]}),
            reply({"content": "Revenue is 20."}),
        ]
        result = run_agent(pd.DataFrame({"quantity": [2], "unit_price": [10]}), "Revenue?", client)
        self.assertEqual(result.evidence[0]["rows"], [(20,)])
        self.assertEqual(result.usage["prompt_tokens"], 20)
        messages = client.complete.call_args.args[0]
        self.assertEqual(messages[-1]["tool_call_id"], "call_1")
        self.assertEqual(json.loads(messages[-1]["content"])["rows"], [[20]])

    def test_rejected_sql_is_sent_back_as_error(self):
        client = MagicMock()
        client.complete.side_effect = [
            reply({"tool_calls": [{"id": "bad", "function": {
                "name": "run_sql", "arguments": '{"sql":"DELETE FROM sales"}'
            }}]}),
            reply({"content": "I could not execute that query."}),
        ]
        result = run_agent(pd.DataFrame({"quantity": [2]}), "Delete sales", client)
        self.assertEqual(result.evidence, [])
        self.assertIn("error", json.loads(client.complete.call_args.args[0][-1]["content"]))

    def test_tool_rounds_are_bounded(self):
        client = MagicMock()
        client.complete.return_value = reply({"tool_calls": [{
            "id": "call_1", "function": {"name": "run_sql", "arguments": '{"sql":"SELECT 1"}'}
        }]})
        with self.assertRaisesRegex(ProviderError, "limit"):
            run_agent(pd.DataFrame({"quantity": [1]}), "Question", client, max_tool_rounds=1)

    def test_plain_answer_has_no_evidence(self):
        client = MagicMock()
        client.complete.return_value = reply({"content": "Which period do you mean?"})
        result = run_agent(pd.DataFrame({"quantity": [1]}), "Which period?", client)
        self.assertEqual(result.evidence, [])


if __name__ == "__main__":
    unittest.main()
