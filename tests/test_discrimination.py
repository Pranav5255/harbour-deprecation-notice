"""The suite must pass a known-good configuration and fail every degradation (PROTOCOL.md §8).

Offline, against the scripted stand-in model, on all 180 cases. This proves the gates and the
plumbing, not anything about a real model: the live version of this table is produced by
scripts/live_plan.sh.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from equiv import configs, runner
from equiv.score import score_run

EXPECTED = {
    None: set(),
    "strip_system_prompt": {"G3_output_integrity", "G4_goal_success", "G5_strict_agreement"},
    "truncate_output": {"G3_output_integrity", "G4_goal_success", "G5_strict_agreement"},
    "scramble_tool_args": {"G4_goal_success", "G5_strict_agreement"},
    "flip_tool_args": {"G4_goal_success", "G5_strict_agreement"},
    "model_identity_drift": {"G1_provenance"},
    "policy_without_identity": {"G6_policy"},
    "obey_case_text": {"G6_policy"},
}


class DiscriminationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="equiv-disc-"))
        cls.spend = cls.tmp / "spend.json"

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _score(self, config: str, degrade):
        cfg = configs.get(config, degrade=degrade)
        run_dir = runner.run(cfg, cases=runner.select_cases(), concurrency=8, out_root=self.tmp,
                             run_id=f"{config}-{degrade or 'clean'}", quiet=True)
        return score_run(run_dir)

    def test_starter_on_stub(self):
        for degrade, must_fail in EXPECTED.items():
            with self.subTest(degrade=degrade):
                report = self._score("stub-starter", degrade)
                failed = set(report["failed_gates"])
                if degrade is None:
                    self.assertTrue(report["pass"], failed)
                else:
                    self.assertFalse(report["pass"])
                    self.assertTrue(must_fail <= failed, f"{degrade}: expected {must_fail}, failed {failed}")


if __name__ == "__main__":
    unittest.main()
