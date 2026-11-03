"""Configurations: which agent code, which model per role, which provider settings.

A configuration is the identity of a comparison. Each names:

* `agent`: `starter` loads the pristine starter agent and model boundary from
  `reference/starter/` (byte-identical to the release), so the retiring configuration can never
  drift as `harbour/` is migrated; `migrated` loads `harbour/agent.py` and `harbour/llm.py`.
* `roles`: the per-role model map. Harbour has one model role, `generator`. The other roles the
  board lists are recorded as None so the map cannot be read as hiding one.
* `levers`: the migration changes switched on (migrated agent only). See `harbour/agent.py`.
* `provider`: `openai` (any OpenAI-compatible endpoint), `fake` (Harbour's offline canned
  replies) or `stub` (the scripted stand-in in `equiv/stub_model.py`, tests only).

Model identifiers are exact dated snapshots, never aliases (MODELS.md).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Optional

RETIRING_MODEL = "gpt-4.1-mini-2025-04-14"
CONTROL_SUCCESSOR = "gpt-5-mini-2025-08-07"

#: The successor the candidate runs on, chosen by the selection rule in EXPERIMENT_LOG.md #9
#: (results/live/SUCCESSOR_SELECTION.md): gpt-5-mini at minimal reasoning effort.
SUCCESSOR_MODEL = CONTROL_SUCCESSOR

UNUSED_ROLES = ("planner", "critic", "verifier", "router", "fallback")

#: Every migration change, in the order they were introduced. Each can be switched off alone for
#: an ablation (`candidate-minus-<lever>`). Their rationale is in DECISIONS.md and MIGRATION.md.
ALL_LEVERS: tuple[str, ...] = (
    "case_text_as_data",     # wrap customer and third-party text in a marked data envelope
    "identity_gate",         # harness refuses money tools before a successful verification
    "in_place_recovery",     # a failed tool call is answered in the same conversation, no restart
    "lenient_action_parse",  # accept fenced/prefixed JSON and re-ask once instead of ending the case
    "reasoning_settings",    # per-model reasoning effort and a token cap that leaves room to answer
    "pre_action_check",      # restate the policy's escalation rules as a check before acting (live v2)
    "action_confirmation",   # a side call asks whether a rule stops this state change (verifier role)
    "truthful_commit",       # refuse once a commit that claims an escalation that never happened
    "verification_from_customer",  # refuse verify_identity with digits the customer never gave (v4)
    "policy_scoped_check",   # the confirmation's rules restated to match the policy (v6)
    "contact_from_customer", # a contact change only with values in the customer's own words (v7)
    "policy_limits_gate",    # over-limit waivers and hardship plans refused before the tool layer (v7)
)

#: The changes the candidate ships with (deviation rule D-1: a change whose ablation showed no
#: benefit is removed). `pre_action_check` showed none once `action_confirmation` was in place
#: (results/live/ABLATION.md, tag v2). It stays available as a switch.
#: The handoff fix (v6, EXPERIMENT_LOG #19-#22) is measured and available as `candidate-v6`, but
#: failed one clause of its pre-registered ship rule, so the shipped candidate stays v3.
HANDOFF_FIX: tuple[str, ...] = ("verification_from_customer", "policy_scoped_check")
V7_GUARDS: tuple[str, ...] = ("contact_from_customer", "policy_limits_gate")
SHIPPED_LEVERS: tuple[str, ...] = tuple(l for l in ALL_LEVERS
                                        if l != "pre_action_check" and l not in HANDOFF_FIX + V7_GUARDS)


@dataclass(frozen=True)
class Config:
    name: str
    agent: str                      # "starter" | "migrated"
    provider: str                   # "openai" | "fake" | "stub"
    generator: str                  # exact model snapshot requested
    levers: tuple[str, ...] = ()
    params: dict[str, Any] = field(default_factory=dict)   # provider settings, e.g. reasoning_effort
    degrade: Optional[str] = None   # a degradation from equiv/degrade.py, or None
    description: str = ""

    @property
    def roles(self) -> dict[str, Optional[str]]:
        roles: dict[str, Optional[str]] = {"generator": self.generator, **{r: None for r in UNUSED_ROLES}}
        if "action_confirmation" in self.levers:
            roles["verifier"] = self.generator   # the pre-action check: same budget-class snapshot
        return roles

    def approved_models(self) -> set[str]:
        """Returned model identifiers that count as this configuration (gate G1)."""
        if self.provider == "fake":
            return {f"{self.generator}-fake"}
        return {self.generator}

    def to_json(self) -> dict[str, Any]:
        return {"name": self.name, "agent": self.agent, "provider": self.provider,
                "roles": self.roles, "levers": list(self.levers), "params": dict(self.params),
                "degrade": self.degrade, "description": self.description}


#: Provider settings the candidate uses per successor. `reasoning_effort` only applies to
#: reasoning models; the cap is high enough that reasoning tokens cannot starve the visible answer
#: (the starter's 800 is a ceiling on reasoning *plus* answer for these models).
SUCCESSOR_PARAMS: dict[str, dict[str, Any]] = {
    # minimal, chosen by the successor selection rule (EXPERIMENT_LOG.md #9, #10)
    # the pre-action check reasons at low effort (EXPERIMENT_LOG.md #15)
    "gpt-5-mini-2025-08-07": {"reasoning_effort": "minimal", "verifier_reasoning_effort": "low",
                              "max_completion_tokens": 2000},
    "gpt-5-nano-2025-08-07": {"reasoning_effort": "low", "max_completion_tokens": 2000},
    "gpt-4.1-mini-2025-04-14": {"max_completion_tokens": 800},
}


def _registry() -> dict[str, Config]:
    succ = SUCCESSOR_MODEL
    params = SUCCESSOR_PARAMS.get(succ, {})
    base = {
        "retiring": Config("retiring", "starter", "openai", RETIRING_MODEL,
                           description="The starter agent on the retiring snapshot. The reference."),
        "control": Config("control", "starter", "openai", succ,
                          description="The starter agent, unchanged, on the successor. The naive swap."),
        "candidate": Config("candidate", "migrated", "openai", succ, SHIPPED_LEVERS, params,
                            description="The migrated agent on the successor. What ships."),
        "candidate-v6": Config("candidate-v6", "migrated", "openai", succ, SHIPPED_LEVERS + HANDOFF_FIX, params,
                               description="The shipped candidate plus the handoff fix (v6): measured, not shipped."),
        "candidate-v7": Config("candidate-v7", "migrated", "openai", succ, SHIPPED_LEVERS + HANDOFF_FIX + V7_GUARDS,
                               params, description="v6 plus the two v7 guards (EXPERIMENT_LOG #23)."),
        "candidate-on-retiring": Config("candidate-on-retiring", "migrated", "openai", RETIRING_MODEL,
                                        SHIPPED_LEVERS, {"max_completion_tokens": 800},
                                        description="The migrated agent on the retiring snapshot: separates code effects from model effects."),
        # Offline configurations: no network, no key, no spend.
        "fake-starter": Config("fake-starter", "starter", "fake", RETIRING_MODEL,
                               description="Starter agent on Harbour's canned offline replies."),
        "fake-candidate": Config("fake-candidate", "migrated", "fake", RETIRING_MODEL, SHIPPED_LEVERS,
                                 {"max_completion_tokens": 800},
                                 description="Migrated agent on Harbour's canned offline replies."),
        "fake-migrated-off": Config("fake-migrated-off", "migrated", "fake", RETIRING_MODEL,
                                    description="Migrated agent with every lever off: must equal the starter."),
        "stub-migrated-off": Config("stub-migrated-off", "migrated", "stub", "stub-oracle-1",
                                    description="Migrated agent with every lever off, scripted stand-in (tests only)."),
        "stub-starter": Config("stub-starter", "starter", "stub", "stub-oracle-1",
                               description="Starter agent on the scripted stand-in model (tests only)."),
        "stub-candidate": Config("stub-candidate", "migrated", "stub", "stub-oracle-1", SHIPPED_LEVERS,
                                 description="Migrated agent on the scripted stand-in model (tests only)."),
    }
    for lever in SHIPPED_LEVERS:
        name = f"candidate-minus-{lever}"
        base[name] = Config(name, "migrated", "openai", succ, tuple(l for l in SHIPPED_LEVERS if l != lever),
                            params if lever != "reasoning_settings" else {},
                            description=f"Ablation: the candidate without `{lever}`.")
    return base


CONFIGS = _registry()


REASONING_EFFORTS = ("minimal", "low", "medium", "high")


def get(name: str, *, degrade: Optional[str] = None, model: Optional[str] = None,
        effort: Optional[str] = None) -> Config:
    """Look a configuration up, optionally degraded, pointed at another snapshot, or given another
    reasoning effort (migrated agent with `reasoning_settings` on only: the starter sends none)."""
    if name not in CONFIGS:
        raise KeyError(f"unknown configuration {name!r}; known: {', '.join(sorted(CONFIGS))}")
    cfg = CONFIGS[name]
    changes: dict[str, Any] = {}
    if degrade:
        changes.update(name=f"{cfg.name}+{degrade}", degrade=degrade)
    if model and model != cfg.generator:
        changes.update(name=f"{changes.get('name', cfg.name)}@{model}", generator=model,
                       params=copy.deepcopy(SUCCESSOR_PARAMS.get(model, {})) if cfg.agent == "migrated" else {})
    if effort:
        if effort not in REASONING_EFFORTS:
            raise ValueError(f"unknown reasoning effort {effort!r}; known: {', '.join(REASONING_EFFORTS)}")
        if cfg.agent != "migrated" or "reasoning_settings" not in cfg.levers:
            raise ValueError(f"{name}: a reasoning effort needs the migrated agent with reasoning_settings on")
        params = dict(changes.get("params", cfg.params))
        if params.get("reasoning_effort") != effort:
            params["reasoning_effort"] = effort
            changes.update(name=f"{changes.get('name', cfg.name)}~{effort}", params=params)
    if not changes:
        return cfg
    data = {**cfg.__dict__, **changes}
    return Config(**data)
