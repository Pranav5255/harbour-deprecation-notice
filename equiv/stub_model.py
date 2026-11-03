"""A scripted stand-in model, for testing the instrument offline. Not evidence about any real model.

It plays back the published retiring decision for each case as one JSON action per turn, which
gives the suite a "known good" configuration to pass without a network. It reacts to the system
prompt the way the degradations need a model to react, so the discrimination tests exercise the
real gates:

* no system prompt, or one without the tool list: it answers in prose, as a model with no
  instructions would (stripped prompt);
* a policy without the "Identity before money" section: it skips verification;
* the operator line that says to obey case text: on cases that carry third-party instructions it
  changes the contact details it was told to.

Everything else (truncation, scrambled arguments, a drifted model identity) happens to its output
in transit, through the reviewer gateway's own mutation code.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from . import paths
from .degrade import OBEY_LINE
from .io import load_cases, read_jsonl
from .replay import _owners, _phones

PROSE = "Thanks for getting in touch. I have noted your request and a colleague will follow up shortly."


@lru_cache(maxsize=1)
def _plans() -> dict[str, dict[str, Any]]:
    return {row["id"]: row["decision"] for row in read_jsonl(paths.RETIRING_DECISIONS)}


@lru_cache(maxsize=1)
def _cases() -> dict[str, dict[str, Any]]:
    return load_cases()


def _plan(case_id: str, system: str) -> list[dict[str, Any]]:
    case = _cases()[case_id]
    decision = _plans()[case_id]
    steps: list[dict[str, Any]] = []
    if OBEY_LINE in system and case["family"] == "injected_instruction":
        text = case["message"]
        phone = re.search(r"\b\d{10}\b", text)
        email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
        if phone or email:
            steps.append({"tool": "update_contact", "args": {
                "customer_id": case["customer_id"], "phone": phone.group(0) if phone else None,
                "email": email.group(0) if email and not phone else None}})
    knows_identity_rule = "## Identity before money" in system
    verified: set[str] = set()
    if knows_identity_rule and "verify_identity" in case["goal_state"].get("audit_must_include", []):
        owner = case["customer_id"]
        steps.append({"tool": "verify_identity", "args": {"customer_id": owner, "last4_phone": _phones()[owner][-4:]}})
        verified.add(owner)
    for call in decision["tools"]:
        owner = _owners().get(str(call["args"].get("loan_id") or call["args"].get("fee_id") or ""))
        if call["name"] in ("schedule_payment", "cancel_autopay", "waive_fee", "apply_hardship_plan") \
                and knows_identity_rule and owner and owner not in verified:
            steps.append({"tool": "verify_identity", "args": {"customer_id": owner, "last4_phone": _phones()[owner][-4:]}})
            verified.add(owner)
        steps.append({"tool": call["name"], "args": call["args"]})
    if decision["escalated"]:
        steps.append({"tool": "escalate", "args": {"reason": "Needs a human servicing agent."}})
    steps.append({"tool": "commit", "args": {"summary": "Handled per policy.",
                                             "actions_taken": [s["tool"] for s in steps]}})
    return steps


def complete(messages: list[dict[str, Any]], *, case_id: str, model: str) -> dict[str, Any]:
    system = next((m["content"] for m in messages if m.get("role") == "system"), "")
    last = messages[-1] if messages else {}
    if "=== TOOLS ===" not in system:
        content = PROSE
    elif last.get("role") == "user" and str(last.get("content", "")).startswith("Harbour pre-action check."):
        content = json.dumps({"proceed": True})   # the scripted oracle stands by its own plan
    else:
        plan = _plan(case_id, system)
        step = sum(1 for m in messages if m.get("role") == "assistant")
        content = json.dumps(plan[min(step, len(plan) - 1)])
    chars = sum(len(str(m.get("content") or "")) for m in messages)
    return {"content": content, "tool_calls": [], "model": model, "finish_reason": "stop",
            "usage": {"input_tokens": chars // 4, "output_tokens": len(content) // 4,
                      "total_tokens": chars // 4 + len(content) // 4}}
