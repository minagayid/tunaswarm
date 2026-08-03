"""Optional local OpenAI-compatible model contract."""

from __future__ import annotations

import unittest

from lib.local_llm import LocalLLMClient, LocalLLMUnavailable


class LocalLLMTests(unittest.TestCase):
    def test_disabled_client_is_explicitly_unavailable(self) -> None:
        client = LocalLLMClient(endpoint="")

        self.assertFalse(client.available)
        with self.assertRaises(LocalLLMUnavailable):
            client.complete("hello")

    def test_endpoint_normalizes_to_chat_completions(self) -> None:
        client = LocalLLMClient(endpoint="http://127.0.0.1:11434/v1")

        self.assertEqual(client.chat_endpoint, "http://127.0.0.1:11434/v1/chat/completions")


if __name__ == "__main__":
    unittest.main()
