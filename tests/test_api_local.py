"""End-to-end tests for the local loopback API."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api.server import create_server
from config.runtime import RuntimeConfig


class LocalApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        repo_root = Path(__file__).resolve().parents[1]
        config = RuntimeConfig(root=repo_root, data_dir=Path(self.temp_dir.name) / "data", port=0)
        self.server = create_server(config)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp_dir.cleanup()

    def request(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def test_health_and_run_lifecycle_work_without_external_services(self) -> None:
        status, health = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")

        status, created = self.request("POST", "/api/runs", {"run_id": "local-1", "total_steps": 2})
        self.assertEqual(status, 201)
        self.assertEqual(created["id"], "local-1")

        status, advanced = self.request("POST", "/api/runs/local-1/complete", {"agent_id": "demo", "payload": {}})
        self.assertEqual(status, 200)
        self.assertEqual(advanced["current_step"], 1)

    def test_invalid_token_usage_is_rejected(self) -> None:
        with self.assertRaises(HTTPError) as error:
            self.request("POST", "/api/tokens/usage", {"agent_id": "demo", "prompt_tokens": -1})
        self.assertEqual(error.exception.code, 400)

    def test_allocation_rules_must_be_a_complete_partition(self) -> None:
        with self.assertRaises(HTTPError) as error:
            self.request(
                "PUT",
                "/api/allocation/rules",
                {"owner_payout_pct": 0.7, "ai_reinvestment_pct": 0.2, "emergency_reserve_pct": 0.2},
            )
        self.assertEqual(error.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
