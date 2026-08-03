"""Input and allocation policy contracts."""

from __future__ import annotations

import unittest

from allocation.profit_allocator import AllocationRules
from api.policy import validate_run_payload, validate_token_usage


class PolicyTests(unittest.TestCase):
    def test_allocation_rules_must_sum_to_one(self) -> None:
        with self.assertRaises(ValueError):
            AllocationRules(owner_payout_pct=0.7, ai_reinvestment_pct=0.2, emergency_reserve_pct=0.2)

    def test_allocation_rules_reject_negative_percentages(self) -> None:
        with self.assertRaises(ValueError):
            AllocationRules(owner_payout_pct=-0.1, ai_reinvestment_pct=0.8, emergency_reserve_pct=0.3)

    def test_run_payload_has_bounded_step_count(self) -> None:
        self.assertEqual(validate_run_payload({"run_id": "demo", "total_steps": 3})["total_steps"], 3)
        with self.assertRaises(ValueError):
            validate_run_payload({"run_id": "demo", "total_steps": 0})

    def test_token_usage_rejects_negative_values(self) -> None:
        with self.assertRaises(ValueError):
            validate_token_usage({"agent_id": "agent", "prompt_tokens": -1})


if __name__ == "__main__":
    unittest.main()
