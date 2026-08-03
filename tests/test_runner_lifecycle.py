"""Workflow runner lifecycle contracts."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from orchestration.runner import SwarmRunner


class RunnerLifecycleTests(unittest.TestCase):
    def test_run_all_creates_and_completes_a_fresh_local_run(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            definitions = Path(__file__).resolve().parents[1] / "agents" / "definitions.json"
            runner = SwarmRunner(data_dir=temp_dir, definitions_path=str(definitions))
            summary = runner.run_all("fresh-run")
            run = runner.engine.get_run("fresh-run")

        self.assertEqual(len(summary), 21)
        self.assertIsNotNone(run)
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.current_step, 21)


if __name__ == "__main__":
    unittest.main()
