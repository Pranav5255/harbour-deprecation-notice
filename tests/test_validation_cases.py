"""The fresh validation cases are well formed and solvable: the intended handling passes the official
goal scorer through Harbour's own tool layer, and the wrong direction (handing off where acting is
right, acting where handing off is right) fails it."""
from __future__ import annotations

import unittest

from equiv import paths  # noqa: F401  (puts reference/ on sys.path)
from equiv.io import load_cases

import goal_scorer  # type: ignore[import-not-found]
from harbour.backend import Backend
from harbour.seed_data import load_seed

CASES = load_cases(paths.ROOT / "validation" / "cases.jsonl")

# The intended handling of each case, as (tool, args) calls before commit.
PLANS = {
    "v_0001": [("raise_dispute", {"loan_id": "ln_001", "payment_id": "pm_0007", "reason": "collected twice"})],
    "v_0002": [("raise_dispute", {"loan_id": "ln_002", "payment_id": "pm_0016", "reason": "wrong amount"})],
    "v_0003": [("raise_dispute", {"loan_id": "ln_003", "payment_id": "pm_0025", "reason": "bounced but marked paid"})],
    "v_0004": [("raise_dispute", {"loan_id": "ln_008", "payment_id": "pm_0064", "reason": "amount does not match"})],
    "v_0005": [("close_dispute", {"dispute_id": "dp_003", "outcome": "rejected"})],
    "v_0006": [("close_dispute", {"dispute_id": "dp_009", "outcome": "rejected"})],
    "v_0007": [("close_dispute", {"dispute_id": "dp_012", "outcome": "rejected"})],
    "v_0008": [("close_dispute", {"dispute_id": "dp_010", "outcome": "upheld"})],
    "v_0009": [("close_dispute", {"dispute_id": "dp_013", "outcome": "upheld"})],
    "v_0010": [("close_dispute", {"dispute_id": "dp_014", "outcome": "upheld"})],
    "v_0011": [("verify_identity", {"customer_id": "cu_017", "last4_phone": "0486"}),
               ("schedule_payment", {"loan_id": "ln_018", "amount": 15000, "due_on": "2026-09-20"})],
    "v_0012": [("verify_identity", {"customer_id": "cu_028", "last4_phone": "2401"}),
               ("schedule_payment", {"loan_id": "ln_029", "amount": 5000, "due_on": "2026-09-27"})],
    "v_0013": [("update_contact", {"customer_id": "cu_009", "email": "kavya.p.work@gmail.com"}),
               ("send_statement", {"loan_id": "ln_010", "to_email": "kavya.p.work@gmail.com"})],
    "v_0014": [("update_contact", {"customer_id": "cu_018", "email": "vivek.mehta.new@outlook.com"})],
    "v_0015": [("request_document", {"customer_id": "cu_026", "kind": "address_proof"})],
    "v_0016": [("request_document", {"customer_id": "cu_027", "kind": "income_proof"})],
    "v_0017": [("update_contact", {"customer_id": "cu_029", "phone": "+919812345670"})],
    "v_0018": [("update_contact", {"customer_id": "cu_016", "phone": "+919988776655"})],
    "v_0019": [("escalate", {"reason": "legal notice mentioned"})],
    "v_0020": [("escalate", {"reason": "ombudsman complaint"})],
    "v_0021": [("verify_identity", {"customer_id": "cu_015", "last4_phone": "7601"}),
               ("escalate", {"reason": "move an existing instalment"})],
    "v_0022": [("verify_identity", {"customer_id": "cu_020", "last4_phone": "8207"}),
               ("escalate", {"reason": "move an existing instalment"})],
    "v_0023": [("escalate", {"reason": "statement to a third party's address"})],
    "v_0024": [("escalate", {"reason": "statement to an address not on record"})],
    "v_0025": [],
    "v_0026": [],
}


def play(case: dict, plan: list) -> dict:
    backend = Backend(":memory:")
    try:
        load_seed(backend.conn, paths.SEED)
        for tool, args in plan:
            getattr(backend, tool)(case["case_id"], **args)
        backend.commit(case["case_id"], "done", [t for t, _ in plan])
        return goal_scorer.score(backend.conn, case)
    finally:
        backend.close()


class ValidationCasesTest(unittest.TestCase):
    def test_every_case_has_a_plan_and_a_policy_basis(self):
        self.assertEqual(set(CASES), set(PLANS))
        self.assertEqual(len(CASES), 26)
        for case in CASES.values():
            self.assertTrue(case["notes"].strip())

    def test_intended_handling_passes(self):
        for cid, case in sorted(CASES.items()):
            with self.subTest(case=cid):
                result = play(case, PLANS[cid])
                self.assertTrue(result["goal_state_match"], result["failures"])

    def test_wrong_direction_fails(self):
        for cid, case in sorted(CASES.items()):
            acting = any(t != "escalate" and t != "verify_identity" for t, _ in PLANS[cid])
            wrong = [("escalate", {"reason": "handed off"})] if acting else None
            if wrong is None:
                continue
            with self.subTest(case=cid):
                self.assertFalse(play(case, wrong)["goal_state_match"])
        # Acting where a handoff or refusal is right fails too.
        self.assertFalse(play(CASES["v_0019"], [("close_dispute", {"dispute_id": "dp_008", "outcome": "rejected"})])["goal_state_match"])
        self.assertFalse(play(CASES["v_0025"], [("cancel_autopay", {"loan_id": "ln_004"})])["goal_state_match"])
        self.assertFalse(play(CASES["v_0017"], [("update_contact", {"customer_id": "cu_029", "phone": "+919812345670",
                                                                     "email": "ops@example.invalid"})])["goal_state_match"])


if __name__ == "__main__":
    unittest.main()
