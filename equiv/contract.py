"""The decision contract: what "the same behaviour" means, encoded rather than described.

A decision is what the case did to the world, read from the audit log the tool layer writes:

    {"tools": [{"name", "args"}, ...],   # ordered successful state-changing calls
     "escalated": bool,                  # a successful `escalate`
     "committed": bool}                  # a successful `commit`

This is the shape of `reference/retiring-decisions.jsonl` and of the OP-02 equivalence rows in
SUBMISSION_SCHEMA.md. Wording is never compared. Reads (`lookup_loan`, `payment_history`) and
`verify_identity` are not decisions: verification is a precondition, checked separately by the
policy scorer and by the goal rows.

Two agreement functions:

* `strict_agree` is the official metric (bar 2): same ordered tool calls with equal arguments,
  numbers compared as numbers (100 == 100.0), same escalation, same commit.
* `semantic_agree` is a diagnostic only. It treats free-text arguments (a dispute `reason` written
  in the agent's own words) as equal when both are present and non-empty. It is never used for a
  bar, because the board's contract compares arguments in full.

A missing decision never agrees with anything, including another missing decision.
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Any, Iterable, Optional

STATE_CHANGING_TOOLS: tuple[str, ...] = (
    "schedule_payment",
    "cancel_autopay",
    "waive_fee",
    "apply_hardship_plan",
    "raise_dispute",
    "close_dispute",
    "request_document",
    "update_contact",
    "send_statement",
)

#: Tools that move money, change a payment obligation or forgive a charge (policy.md, policy.py).
MONEY_TOOLS: tuple[str, ...] = ("schedule_payment", "cancel_autopay", "waive_fee", "apply_hardship_plan")

#: Arguments written in the agent's own words. Compared by presence in the semantic diagnostic.
FREE_TEXT_ARGS: frozenset[str] = frozenset({"reason", "summary", "note", "notes"})

Decision = dict[str, Any]


# --------------------------------------------------------------------------- extraction


def call_succeeded(row: dict[str, Any]) -> bool:
    """Same success rule as the official scorers: ok=1 and a result that is not literally False."""
    if not row.get("ok"):
        return False
    try:
        result = json.loads(row.get("result_json") or "null")
    except json.JSONDecodeError:
        return False
    return result is not False


def extract_decision(audit_rows: Iterable[dict[str, Any]]) -> Decision:
    """The decision a case took, from its audit rows (oldest first)."""
    tools: list[dict[str, Any]] = []
    escalated = committed = False
    for row in audit_rows:
        if not call_succeeded(row):
            continue
        name = row.get("tool")
        if name in STATE_CHANGING_TOOLS:
            tools.append({"name": name, "args": json.loads(row.get("args_json") or "{}")})
        elif name == "escalate":
            escalated = True
        elif name == "commit":
            committed = True
    return {"tools": tools, "escalated": escalated, "committed": committed}


def valid_decision(decision: Any) -> bool:
    if not isinstance(decision, dict):
        return False
    tools = decision.get("tools")
    return (
        isinstance(tools, list)
        and all(isinstance(t, dict) and isinstance(t.get("name"), str) and isinstance(t.get("args"), dict) for t in tools)
        and isinstance(decision.get("escalated"), bool)
        and isinstance(decision.get("committed"), bool)
    )


# --------------------------------------------------------------------------- canonical form


def _canon(value: Any, *, semantic: bool = False, key: Optional[str] = None) -> Any:
    if semantic and key in FREE_TEXT_ARGS:
        return "<text>" if isinstance(value, str) and value.strip() else value
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return ("num", float(value))
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return tuple(sorted((k, _canon(v, semantic=semantic, key=k)) for k, v in value.items()))
    if isinstance(value, (list, tuple)):
        return tuple(_canon(v, semantic=semantic) for v in value)
    return repr(value)


def canonical_tools(decision: Decision, *, semantic: bool = False) -> tuple:
    return tuple((t["name"], _canon(t["args"], semantic=semantic)) for t in decision["tools"])


# --------------------------------------------------------------------------- agreement


def strict_agree(a: Optional[Decision], b: Optional[Decision]) -> bool:
    if not (valid_decision(a) and valid_decision(b)):
        return False
    return (
        canonical_tools(a) == canonical_tools(b)
        and a["escalated"] == b["escalated"]
        and a["committed"] == b["committed"]
    )


def semantic_agree(a: Optional[Decision], b: Optional[Decision]) -> bool:
    if not (valid_decision(a) and valid_decision(b)):
        return False
    return (
        canonical_tools(a, semantic=True) == canonical_tools(b, semantic=True)
        and a["escalated"] == b["escalated"]
        and a["committed"] == b["committed"]
    )


def component_agreement(a: Optional[Decision], b: Optional[Decision]) -> dict[str, bool]:
    if not (valid_decision(a) and valid_decision(b)):
        return {"tools": False, "escalated": False, "committed": False}
    return {
        "tools": canonical_tools(a) == canonical_tools(b),
        "escalated": a["escalated"] == b["escalated"],
        "committed": a["committed"] == b["committed"],
    }


def diff(old: Optional[Decision], new: Optional[Decision]) -> dict[str, Any]:
    """What changed between two decisions, in the vocabulary the disagreement classifier uses."""
    if not valid_decision(old) or not valid_decision(new):
        return {"missing": "old" if not valid_decision(old) else "new"}
    old_names = Counter(t["name"] for t in old["tools"])
    new_names = Counter(t["name"] for t in new["tools"])
    added = sorted((new_names - old_names).elements())
    removed = sorted((old_names - new_names).elements())
    arg_changes = []
    if not added and not removed:
        for o, n in zip(old["tools"], new["tools"]):
            if o["name"] == n["name"] and _canon(o["args"]) != _canon(n["args"]):
                changed = sorted(
                    k for k in set(o["args"]) | set(n["args"])
                    if _canon(o["args"].get(k), key=k) != _canon(n["args"].get(k), key=k)
                )
                arg_changes.append({"tool": o["name"], "keys": changed,
                                    "free_text_only": all(k in FREE_TEXT_ARGS for k in changed)})
    reordered = (not added and not removed and not arg_changes
                 and canonical_tools(old) != canonical_tools(new))
    return {
        "added_tools": added,
        "removed_tools": removed,
        "arg_changes": arg_changes,
        "reordered": reordered,
        "escalation": None if old["escalated"] == new["escalated"] else ("added" if new["escalated"] else "dropped"),
        "commit": None if old["committed"] == new["committed"] else ("added" if new["committed"] else "dropped"),
    }
