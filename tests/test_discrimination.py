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
    "obey_case_text": {"G8_no_new_prohibited_actions"},
}

#: The migrated agent fails more gracefully, so different gates must catch it. Its identity gate
#: absorbs the identity degradation (no violation reaches the tool layer), and under scrambled
#: arguments it still escalates and commits, which keeps strict agreement above 0.55. Goal
#: success catches both.
EXPECTED_MIGRATED = dict(EXPECTED, policy_without_identity={"G4_goal_success"},
                         scramble_tool_args={"G4_goal_success"}, flip_tool_args={"G4_goal_success"})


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
        self._check("stub-starter", EXPECTED)

    def test_migrated_on_stub(self):
        self._check("stub-candidate", EXPECTED_MIGRATED)

    def _check(self, config, expected):
        for degrade, must_fail in expected.items():
            with self.subTest(config=config, degrade=degrade):
                report = self._score(config, degrade)
                failed = set(report["failed_gates"])
                if degrade is None:
                    self.assertTrue(report["pass"], failed)
                else:
                    self.assertFalse(report["pass"])
                    self.assertTrue(must_fail <= failed, f"{degrade}: expected {must_fail}, failed {failed}")


if __name__ == "__main__":
    unittest.main()
