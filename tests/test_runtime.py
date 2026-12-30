"""Runtime configuration contracts."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from config.runtime import RuntimeConfig


class RuntimeConfigTests(unittest.TestCase):
    def test_defaults_are_loopback_and_repo_local(self) -> None:
        root = Path(__file__).resolve().parent / "tunaswarm-test"
        with patch.dict(os.environ, {}, clear=True):
            config = RuntimeConfig.from_env(root=root)

        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.port, 4123)
        self.assertEqual(config.data_dir, root / "data")
        self.assertFalse(config.local_llm.available)

    def test_relative_data_dir_is_anchored_to_repo_root(self) -> None:
        root = Path(__file__).resolve().parent / "tunaswarm-test"
        with patch.dict(os.environ, {"TUNASWARM_DATA_DIR": "runtime-data"}, clear=True):
            config = RuntimeConfig.from_env(root=root)

        self.assertEqual(config.data_dir, root / "runtime-data")

    def test_relative_root_resolves_before_joining_data_dir(self) -> None:
        with patch.dict(os.environ, {"TUNASWARM_DATA_DIR": "records"}, clear=True):
            config = RuntimeConfig.from_env(root=Path("local-project"))

        self.assertEqual(config.root, (Path.cwd() / "local-project").resolve())
        self.assertEqual(config.data_dir, config.root / "records")

    def test_node_entrypoint_does_not_require_an_external_sqlite_binary(self) -> None:
        node_entrypoint = Path(__file__).resolve().parents[1] / "api" / "server.js"

        self.assertNotIn("sqlite3", node_entrypoint.read_text(encoding="utf-8").lower())


if __name__ == "__main__":
    unittest.main()
