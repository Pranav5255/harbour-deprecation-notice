"""The retiring configuration must run the starter exactly as shipped, policy included."""
import unittest

from equiv import paths  # noqa: F401
from equiv.runner import _load_starter


class StarterFidelityTest(unittest.TestCase):
    def test_starter_prompt_carries_the_real_policy(self):
        agent, _ = _load_starter()
        prompt = agent.build_system_prompt()
        self.assertIn("## Identity before money", prompt)
        self.assertNotIn("policy.md not found", prompt)
        self.assertEqual(agent.load_policy(), (paths.ROOT / "reference" / "starter" / "policy.md").read_text())

    def test_starter_prompt_matches_the_release_policy(self):
        agent, _ = _load_starter()
        release_policy = (paths.ROOT / "reference" / "starter" / "policy.md").read_text()
        self.assertEqual(agent.build_system_prompt(), agent.build_system_prompt(release_policy))


if __name__ == "__main__":
    unittest.main()
