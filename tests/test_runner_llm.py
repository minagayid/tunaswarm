"""Integration contract for the optional local model backend."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from orchestration.runner import AgentContext, run_profile_optimizer
from tracking.token_tracker import TokenTracker


class _LLMHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        payload = {"choices": [{"message": {"content": "Local draft from gpt-oss"}}]}
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        return


class RunnerLLMTests(unittest.TestCase):
    def test_profile_optimizer_uses_an_opt_in_local_backend(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _LLMHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_address[1]}/v1"
        context = AgentContext()
        context.set("leads", {"leads": [{"id": "lead-1", "title": "Python task", "platform": "local", "budget_usd": 100}]})
        try:
            with tempfile.TemporaryDirectory() as temp_dir, patch.dict(os.environ, {"LOCAL_LLM_BASE_URL": endpoint, "LOCAL_LLM_MODEL": "gpt-oss-20b"}, clear=False):
                result = run_profile_optimizer(context, "run-llm", TokenTracker(temp_dir))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(result["proposals"][0]["model"], "gpt-oss-20b")
        self.assertEqual(result["proposals"][0]["proposal"], "Local draft from gpt-oss")


if __name__ == "__main__":
    unittest.main()
