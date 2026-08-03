"""Standard-library tests for all registered TunaSwarm agents."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from orchestration.runner import AGENTS, AgentContext, SwarmRunner
from tracking.token_tracker import TokenTracker


class AgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name) / "data"
        self.definitions_path = Path(__file__).resolve().parents[1] / "agents" / "definitions.json"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def load_definitions(self) -> dict:
        return json.loads(self.definitions_path.read_text(encoding="utf-8"))

    def test_definitions_load_and_have_unique_agents(self) -> None:
        data = self.load_definitions()
        self.assertIn("agents", data)
        self.assertIn("default_flow", data)
        self.assertGreaterEqual(len(data["agents"]), 21)
        ids = [agent["id"] for agent in data["agents"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_default_flow_matches_registry(self) -> None:
        for agent_id in self.load_definitions()["default_flow"]:
            self.assertIn(agent_id, AGENTS)

    def test_every_agent_returns_a_non_empty_result(self) -> None:
        SwarmRunner(data_dir=str(self.data_dir), definitions_path=str(self.definitions_path))
        context = AgentContext()
        for agent_id, function in AGENTS.items():
            with self.subTest(agent_id=agent_id):
                result = function(context, f"run-{agent_id}", TokenTracker(data_dir=str(self.data_dir)))
                self.assertIsInstance(result, dict)
                self.assertTrue(result)

    def test_full_twenty_one_agent_flow_is_local_and_non_executing(self) -> None:
        runner = SwarmRunner(data_dir=str(self.data_dir), definitions_path=str(self.definitions_path))
        context = AgentContext()
        tracker = TokenTracker(data_dir=str(self.data_dir))
        outputs: dict = {}
        for agent_id in runner.default_flow:
            result = AGENTS[agent_id](context, "sandbox-flow-test", tracker)
            outputs[agent_id] = result
            context.set(agent_id, result)

        self.assertEqual(len(outputs), 21)
        self.assertEqual(outputs["software-engineer-agent"]["deployment"]["status"], "not_deployed")
        self.assertFalse(outputs["collector-agent"]["cashflow_recorded"])
        self.assertEqual(outputs["economics-agent"]["revenue_usd"], 0)
        self.assertEqual(outputs["cybersecurity-agent"]["compliance_summary"]["status"], "not_assessed")
        self.assertTrue(outputs["crypto-stock-agent"]["requires_confirmation"])
        self.assertTrue(outputs["domain-flip-agent"]["requires_confirmation"])


if __name__ == "__main__":
    unittest.main()
