"""The observer records cached input tokens and an estimated bill, without touching benchmark cost."""
from __future__ import annotations

import tempfile
import types
import unittest
from pathlib import Path

from equiv import configs, prices
from equiv.observe import CaseContext, Observer, SpendGuard, current_case

# A stand-in client shaped like both Harbour clients: `complete` calls the module-level
# `_normalise` on the provider's raw JSON, which drops `prompt_tokens_details`.
CLIENT_SOURCE = '''
def _normalise(raw, model):
    u = raw["usage"]
    return {"content": '{"tool": "commit", "args": {}}', "tool_calls": [], "model": raw["model"],
            "finish_reason": "stop",
            "usage": {"input_tokens": u["prompt_tokens"], "output_tokens": u["completion_tokens"]}}

def complete(messages, *, max_tokens=800, tools=None, **extra):
    return _normalise(RAW, "requested")
'''


def client(raw: dict) -> types.ModuleType:
    module = types.ModuleType("fake_client")
    module.RAW = raw
    exec(CLIENT_SOURCE, module.__dict__)
    return module


class BillingTest(unittest.TestCase):
    def call(self, raw: dict) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            guard = SpendGuard(40.0, Path(tmp) / "spend.json")
            observer = Observer(configs.get("candidate"), guard, lambda text: {"tool": "commit"})
            module = client(raw)
            observer.install(module)
            ctx = CaseContext("c_x", 1)
            token = current_case.set(ctx)
            try:
                module.complete([{"role": "user", "content": "hi"}])
            finally:
                current_case.reset(token)
            return ctx.calls[0]

    def test_cached_tokens_lower_the_estimated_bill_not_the_benchmark_cost(self):
        raw = {"model": "gpt-5-mini-2025-08-07",
               "usage": {"prompt_tokens": 3000, "completion_tokens": 100,
                         "prompt_tokens_details": {"cached_tokens": 2816}}}
        record = self.call(raw)
        self.assertEqual(record["cached_input_tokens"], 2816)
        self.assertAlmostEqual(record["cost_usd"], (3000 * 0.25 + 100 * 2.00) / 1e6)
        self.assertAlmostEqual(record["billed_usd_est"], (184 * 0.25 + 2816 * 0.025 + 100 * 2.00) / 1e6)
        self.assertLess(record["billed_usd_est"], record["cost_usd"])

    def test_no_cache_report_means_no_estimate(self):
        record = self.call({"model": "gpt-5-mini-2025-08-07",
                            "usage": {"prompt_tokens": 3000, "completion_tokens": 100}})
        self.assertIsNone(record["cached_input_tokens"])
        self.assertIsNone(record["billed_usd_est"])
        self.assertIsNotNone(record["cost_usd"])

    def test_cached_rates_only_for_priced_models(self):
        self.assertEqual(set(prices.CACHED_INPUT) - set(prices.PINNED) - set(prices.CANDIDATES), set())
        self.assertIsNone(prices.billed_cost("unknown-model", 10, 5, 1))


if __name__ == "__main__":
    unittest.main()
