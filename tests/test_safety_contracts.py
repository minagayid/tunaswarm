"""Safety and local-run contracts for TunaSwarm."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from orchestration.runner import (
    AgentContext,
    run_collector_agent,
    run_crypto_stock_agent,
    run_domain_flip_agent,
    run_senior_engineer_agent,
)
from platforms.base import ProposalResult
from platforms.upwork_stub import UpworkClient
from tracking.token_tracker import TokenTracker


class SafetyContractTests(unittest.TestCase):
    def test_platform_proposals_are_drafts_and_never_submitted_externally(self) -> None:
        result = UpworkClient().submit_proposal("upwork-1", "Draft proposal")

        self.assertEqual(result.status, "draft")
        self.assertTrue(getattr(result, "external_action_required", False))
        self.assertFalse(getattr(result, "external_action_performed", True))

    def test_crypto_agent_reports_paper_analysis_without_executing_trades(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = run_crypto_stock_agent(AgentContext(), "run-crypto", TokenTracker(temp_dir))

        self.assertEqual(result["mode"], "paper")
        self.assertTrue(result["requires_confirmation"])
        self.assertTrue(all(t["status"] != "executed" for t in result["trade_executions"]))

    def test_domain_agent_does_not_claim_to_purchase_or_list_domains(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = run_domain_flip_agent(AgentContext(), "run-domains", TokenTracker(temp_dir))

        self.assertEqual(result["purchased_domains"], [])
        self.assertEqual(result["listed_domains"], [])
        self.assertTrue(result["requires_confirmation"])

    def test_collector_does_not_claim_payment_was_received(self) -> None:
        context = AgentContext()
        context.set("invoices", {"invoices": [{"invoice_id": "inv-1", "amount_usd": 100}]})
        with tempfile.TemporaryDirectory() as temp_dir:
            result = run_collector_agent(context, "run-payments", TokenTracker(temp_dir))

        self.assertTrue(all(p["status"] != "paid" for p in result["payments"]))
        self.assertFalse(result["cashflow_recorded"])

    def test_engineer_agent_never_reports_a_deployment(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = run_senior_engineer_agent(AgentContext(), "run-engineer", TokenTracker(temp_dir))

        self.assertNotIn("deployed_app_url", result)
        self.assertEqual(result["deployment"]["status"], "not_deployed")

    def test_proposal_result_defaults_to_a_local_draft(self) -> None:
        result = ProposalResult(job_id="job-1")

        self.assertEqual(result.status, "draft")


class DownloadContractTests(unittest.TestCase):
    def test_smoke_test_resolves_the_repository_root(self) -> None:
        from tests import smoke_tests

        expected_root = Path(__file__).resolve().parents[1]
        self.assertEqual(Path(smoke_tests.PLATFORMS_PATH).resolve(), expected_root)


if __name__ == "__main__":
    unittest.main()
