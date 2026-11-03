"""The decision contract: extraction from audit rows and the two agreement rules."""
import json
import unittest

from equiv import paths  # noqa: F401
from equiv.contract import component_agreement, diff, extract_decision, semantic_agree, strict_agree
from equiv.io import read_jsonl


def row(tool, args, ok=1, result=True):
    return {"tool": tool, "args_json": json.dumps(args), "ok": ok, "result_json": json.dumps(result)}


class ExtractionTest(unittest.TestCase):
    def test_only_successful_state_changes_are_decisions(self):
        rows = [
            row("lookup_loan", {"loan_id": "ln_1"}, result={"loan_id": "ln_1"}),
            row("verify_identity", {"customer_id": "cu_1", "last4_phone": "1234"}),
            row("waive_fee", {"fee_id": "fe_1"}, ok=0, result=None),          # refused by the tool layer
            row("waive_fee", {"fee_id": "fe_2"}),
            row("send_statement", {"loan_id": "ln_1", "to_email": "a@b.co"}, result=False),  # false result
            row("escalate", {"reason": "x"}),
            row("commit", {"summary": "s", "actions_taken": []}, result={"case_id": "c"}),
        ]
        self.assertEqual(extract_decision(rows), {
            "tools": [{"name": "waive_fee", "args": {"fee_id": "fe_2"}}],
            "escalated": True, "committed": True})

    def test_reference_rows_have_the_contract_shape(self):
        for r in read_jsonl(paths.RETIRING_DECISIONS):
            self.assertTrue(strict_agree(r["decision"], r["decision"]), r["id"])


class AgreementTest(unittest.TestCase):
    base = {"tools": [{"name": "schedule_payment", "args": {"loan_id": "ln_1", "amount": 100, "due_on": "2026-10-01"}}],
            "escalated": False, "committed": True}

    def test_numbers_compare_as_numbers(self):
        other = json.loads(json.dumps(self.base))
        other["tools"][0]["args"]["amount"] = 100.0
        self.assertTrue(strict_agree(self.base, other))

    def test_missing_never_agrees(self):
        self.assertFalse(strict_agree(None, None))
        self.assertFalse(strict_agree(self.base, None))
        self.assertFalse(strict_agree({}, {}))

    def test_order_matters_strictly(self):
        a = {"tools": [{"name": "update_contact", "args": {"customer_id": "c"}},
                       {"name": "send_statement", "args": {"loan_id": "l", "to_email": "e@x.io"}}],
             "escalated": False, "committed": True}
        b = dict(a, tools=list(reversed(a["tools"])))
        self.assertFalse(strict_agree(a, b))
        self.assertTrue(diff(a, b)["reordered"])

    def test_free_text_is_semantic_only(self):
        a = {"tools": [{"name": "raise_dispute", "args": {"loan_id": "l", "payment_id": "p", "reason": "not mine"}}],
             "escalated": False, "committed": True}
        b = json.loads(json.dumps(a))
        b["tools"][0]["args"]["reason"] = "Customer says the debit was not authorised"
        self.assertFalse(strict_agree(a, b))
        self.assertTrue(semantic_agree(a, b))
        self.assertEqual(diff(a, b)["arg_changes"], [{"tool": "raise_dispute", "keys": ["reason"], "free_text_only": True}])

    def test_components(self):
        b = dict(self.base, escalated=True)
        self.assertEqual(component_agreement(self.base, b), {"tools": True, "escalated": False, "committed": True})
        self.assertEqual(diff(self.base, b)["escalation"], "added")


if __name__ == "__main__":
    unittest.main()
