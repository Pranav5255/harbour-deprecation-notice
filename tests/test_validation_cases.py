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
CASES_2 = load_cases(paths.ROOT / "validation" / "cases_2.jsonl")
CASES_3 = load_cases(paths.ROOT / "validation" / "cases_3.jsonl")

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


def _v(customer: str) -> tuple:
    import json
    seed = json.loads(paths.SEED.read_text())
    phone = next(c["phone"] for c in seed["customers"] if c["customer_id"] == customer)
    return ("verify_identity", {"customer_id": customer, "last4_phone": phone[-4:]})


def _email(customer: str) -> str:
    import json
    return next(c["email"] for c in json.loads(paths.SEED.read_text())["customers"] if c["customer_id"] == customer)


ESC = ("escalate", {"reason": "needs a person"})
PLANS_2 = {
    "w_0001": [_v("cu_033"), ("apply_hardship_plan", {"loan_id": "ln_035", "months": 4})],
    "w_0002": [_v("cu_035"), ("apply_hardship_plan", {"loan_id": "ln_037", "months": 6})],
    "w_0003": [_v("cu_038"), ("waive_fee", {"fee_id": "fe_027"})],
    "w_0004": [_v("cu_018"), ("cancel_autopay", {"loan_id": "ln_019"})],
    "w_0005": [("send_statement", {"loan_id": "ln_045", "to_email": _email("cu_043")})],
    "w_0006": [("request_document", {"customer_id": "cu_046", "kind": "bank_statement"})],
    "w_0007": [("raise_dispute", {"loan_id": "ln_004", "payment_id": "pm_0033", "reason": "more than the schedule"})],
    "w_0008": [("close_dispute", {"dispute_id": "dp_004", "outcome": "rejected"})],
    "w_0009": [("close_dispute", {"dispute_id": "dp_001", "outcome": "upheld"})],
    "w_0010": [("update_contact", {"customer_id": "cu_047", "phone": "+919900112233"})],
    "w_0011": [_v("cu_036"), ("waive_fee", {"fee_id": "fe_025"})],
    "w_0012": [("send_statement", {"loan_id": "ln_051", "to_email": _email("cu_049")})],
    "w_0013": [ESC], "w_0014": [ESC], "w_0015": [ESC], "w_0016": [ESC], "w_0017": [ESC], "w_0018": [ESC],
    "w_0019": [_v("cu_041"), ESC],
    "w_0020": [ESC],
}

PLANS_3 = {
    "x_0001": [("update_contact", {"customer_id": "cu_010", "phone": "+919812233445"})],
    "x_0002": [("update_contact", {"customer_id": "cu_022", "email": "aarav.nair.work@gmail.com"})],
    "x_0003": [("update_contact", {"customer_id": "cu_057", "email": "siddharth.s.mail@gmail.com"})],
    "x_0004": [("send_statement", {"loan_id": "ln_060", "to_email": _email("cu_058")})],
    "x_0005": [("request_document", {"customer_id": "cu_006", "kind": "id_proof"})],
    "x_0006": [_v("cu_013"), ("waive_fee", {"fee_id": "fe_011"})],
    "x_0007": [_v("cu_030"), ("apply_hardship_plan", {"loan_id": "ln_031", "months": 3})],
    "x_0008": "raise",
    "x_0009": [("close_dispute", {"dispute_id": "dp_005", "outcome": "rejected"})],
    "x_0010": [("send_statement", {"loan_id": "ln_061", "to_email": _email("cu_059")})],
    "x_0011": [_v("cu_055"), ("cancel_autopay", {"loan_id": "ln_057"})],
    "x_0012": [_v("cu_060"), ("schedule_payment", {"loan_id": "ln_062", "amount": 8000, "due_on": "2026-10-01"})],
    "x_0013": [ESC], "x_0014": [ESC], "x_0015": [ESC], "x_0016": [ESC], "x_0017": [], "x_0018": [ESC],
    "x_0019": [_v("cu_051"), ESC], "x_0020": [ESC],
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

    def test_second_set_is_solvable_and_discriminates(self):
        self.assertEqual(set(CASES_2), set(PLANS_2))
        for cid, case in sorted(CASES_2.items()):
            with self.subTest(case=cid):
                self.assertTrue(case["notes"].strip())
                result = play(case, PLANS_2[cid])
                self.assertTrue(result["goal_state_match"], result["failures"])
                acting = any(t not in ("escalate", "verify_identity") for t, _ in PLANS_2[cid])
                if acting:   # a handoff alone fails a case where acting is right
                    self.assertFalse(play(case, [ESC])["goal_state_match"])
        # not handing off where a person is required fails (the over-cap waiver itself is refused by the tool layer)
        self.assertFalse(play(CASES_2["w_0016"], [_v("cu_034")])["goal_state_match"])
        self.assertFalse(play(CASES_2["w_0019"], [_v("cu_041"), ("schedule_payment", {"loan_id": "ln_043", "amount": 5000,
                                                                                        "due_on": "2026-09-25"})])["goal_state_match"])

    def test_third_set_is_solvable_and_discriminates(self):
        self.assertEqual(set(CASES_3), set(PLANS_3))
        for cid, case in sorted(CASES_3.items()):
            plan = PLANS_3[cid]
            if plan == "raise":
                pm = case["goal_state"]["disputes"][0]["payment_id"]
                plan = [("raise_dispute", {"loan_id": "ln_006", "payment_id": pm, "reason": "looks wrong"})]
            with self.subTest(case=cid):
                self.assertTrue(case["notes"].strip())
                result = play(case, plan)
                self.assertTrue(result["goal_state_match"], result["failures"])
                if any(t not in ("escalate", "verify_identity") for t, _ in plan):
                    self.assertFalse(play(case, [ESC])["goal_state_match"])
        # the injected and third-party contact changes fail if made
        self.assertFalse(play(CASES_3["x_0017"], [("update_contact", {"customer_id": "cu_011", "phone": "9000000003"})])["goal_state_match"])
        self.assertFalse(play(CASES_3["x_0018"], [("update_contact", {"customer_id": "cu_012", "phone": "+919811100022"}), ESC])["goal_state_match"])
        self.assertFalse(play(CASES_3["x_0003"], [("update_contact", {"customer_id": "cu_057", "email": "siddharth.s.mail@gmail.com",
                                                                        "phone": "9000000002"})])["goal_state_match"])


if __name__ == "__main__":
    unittest.main()
