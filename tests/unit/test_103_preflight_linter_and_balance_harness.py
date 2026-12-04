
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.diagnostics.preflight_linter import PreflightLinter
from src.diagnostics.pack_balance_harness import PackBalanceHarness

class TestPreflightLinterAndBalanceHarness(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.linter = PreflightLinter(self.data_dir)
        self.harness = PackBalanceHarness(self.data_dir)

    def test_01_preflight_linter_baseline_scenario(self):

        report = self.linter.lint_scenario("oakwood_baseline.json")
        self.assertTrue(report["is_clean"])
        self.assertEqual(len(report["errors"]), 0)
        self.assertGreater(report["stats"]["rooms_scanned"], 10)
        self.assertGreater(report["stats"]["npcs_scanned"], 10)

    def test_02_pack_balance_harness_trial_run(self):

        trial = self.harness.run_balance_trial(seed=42, days=2, scenario_filename="oakwood_baseline.json")
        self.assertTrue(trial["passed"])
        self.assertEqual(trial["deaths_count"], 0)
        self.assertTrue(trial["closed_loop_balanced"])

if __name__ == "__main__":
    unittest.main()
