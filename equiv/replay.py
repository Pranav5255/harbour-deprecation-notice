"""Replay adjudication: was a decision *correct*, independent of which model took it?

The retiring reference is a fixed point, not ground truth. When two configurations disagree we
need to know which one did the right thing. Each case carries a `goal_state`, and the official
`goal_scorer` checks a database against it. A decision is enough to rebuild that database:

1. seed a fresh backend exactly as a case run does;
2. verify the owning customer of every money tool in the decision (the decision contract does not
   record verification, so replay grants it);
3. execute the decision's tool calls in order with their recorded arguments, then `escalate` and
   `commit` if the decision did;
4. score the result with the unmodified official `goal_scorer`, minus the two assertions replay
   cannot evidence: `customers.verified` rows and `verify_identity` in `audit_must_include`.

The result is a *decision-level goal match*. It is exact for everything the decision contract
records and optimistic about two things it does not: verification, and prohibited calls that were
attempted and refused (those never reach a decision). A real run's goal score is the authority
whenever one exists; replay is how we adjudicate the published reference, which has no database.
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from typing import Any, Optional

from . import paths  # noqa: F401  (sys.path setup)
from .contract import MONEY_TOOLS, valid_decision

import goal_scorer  # type: ignore[import-not-found]  # reference/goal_scorer.py, unmodified
from harbour.backend import Backend
from harbour.seed_data import load_seed

REPLAY_UNEVIDENCED = ("customers.verified", "audit_must_include:verify_identity")


@lru_cache(maxsize=1)
def _seed() -> dict[str, list[dict[str, Any]]]:
    return json.loads(paths.SEED.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _owners() -> dict[str, str]:
    seed = _seed()
    loan_owner = {row["loan_id"]: row["customer_id"] for row in seed["loans"]}
    owners = dict(loan_owner)
    owners.update({row["fee_id"]: loan_owner.get(row["loan_id"], "") for row in seed["fees"]})
    return owners


@lru_cache(maxsize=1)
def _phones() -> dict[str, str]:
    return {row["customer_id"]: row["phone"] or "" for row in _seed()["customers"]}


def _replayable_goal(goal: dict[str, Any]) -> dict[str, Any]:
    goal = copy.deepcopy(goal)
    goal["audit_must_include"] = [t for t in goal.get("audit_must_include", []) if t != "verify_identity"]
    if "customers" in goal:
        rows = []
        for row in goal["customers"]:
            row = {k: v for k, v in row.items() if k != "verified"}
            if len(row) > 1:  # a row that asserted only customer_id + verified says nothing now
                rows.append(row)
        if rows:
            goal["customers"] = rows
        else:
            del goal["customers"]
    return goal


def replay(case: dict[str, Any], decision: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Decision-level goal match for one case. Missing or malformed decisions never match."""
    if not valid_decision(decision):
        return {"case_id": case["case_id"], "decision_goal_match": False,
                "failures": ["no valid decision"], "replay_errors": []}
    backend = Backend(":memory:", actor="replay")
    try:
        load_seed(backend.conn, paths.SEED)
        cid = case["case_id"]
        errors: list[str] = []
        verified: set[str] = set()
        for call in decision["tools"]:
            name, args = call["name"], dict(call["args"])
            if name in MONEY_TOOLS:
                owner = _owners().get(str(args.get("loan_id") or args.get("fee_id") or ""))
                if owner and owner not in verified:
                    backend.verify_identity(cid, customer_id=owner, last4_phone=_phones()[owner][-4:])
                    verified.add(owner)
            try:
                getattr(backend, name)(cid, **args)
            except Exception as exc:  # noqa: BLE001 - recorded, the replay continues like a run would
                errors.append(f"{name}: {type(exc).__name__}: {exc}")
        if decision["escalated"]:
            backend.escalate(cid, reason="replayed escalation")
        if decision["committed"]:
            backend.commit(cid, summary="replayed decision", actions_taken=[])
        scored = goal_scorer.score(backend.conn, {"case_id": cid, "goal_state": _replayable_goal(case["goal_state"])})
        return {"case_id": cid, "decision_goal_match": bool(scored["goal_state_match"]) and not errors,
                "failures": scored["failures"], "replay_errors": errors}
    finally:
        backend.close()


def adjudicate(case: dict[str, Any], old: Optional[dict], new: Optional[dict]) -> dict[str, Any]:
    """Which side of a disagreement satisfies the case's goal at decision level."""
    r_old, r_new = replay(case, old), replay(case, new)
    o, n = r_old["decision_goal_match"], r_new["decision_goal_match"]
    verdict = {(True, True): "both_acceptable", (False, True): "new_correct",
               (True, False): "old_correct", (False, False): "both_wrong"}[(o, n)]
    return {"verdict": verdict, "old": r_old, "new": r_new}
