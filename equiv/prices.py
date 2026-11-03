"""List prices, USD per million uncached text tokens, keyed by the exact returned model identifier.

Pricing follows the board's rules (MODELS.md): match the *returned* identifier exactly, never by
prefix; an unknown model is unpriced (None), never free; cache discounts are not credited.

`PINNED` holds the two fixed reference roles verified by the board. `CANDIDATES` holds other
budget-class models we may probe, with the public source we would cite. A candidate rate is used
only once its `verified_on` date is filled in from the provider's page; until then its cost is
None and any run that uses it is reported as unpriced (and cannot claim bar 5).
"""
from __future__ import annotations

from typing import Optional

PINNED: dict[str, dict] = {
    "gpt-4.1-mini-2025-04-14": {"input": 0.40, "output": 1.60, "source": "MODELS.md (board pin, verified 2026-09-06)"},
    "gpt-5-mini-2025-08-07": {"input": 0.25, "output": 2.00, "source": "MODELS.md (board pin, verified 2026-09-06)"},
}

CANDIDATES: dict[str, dict] = {
    # Model page and pricing page agree: $0.05 in / $0.40 out (cached $0.005, not credited).
    "gpt-5-nano-2025-08-07": {"input": 0.05, "output": 0.40, "verified_on": "2026-11-03",
                              "source": "https://developers.openai.com/api/docs/models/gpt-5-nano"},
    "claude-haiku-4-5-20251001": {"input": 1.00, "output": 5.00, "verified_on": None,
                                  "source": "https://platform.claude.com/docs/en/about-claude/pricing"},
}

#: Offline models cost nothing and are labelled as such everywhere they appear.
OFFLINE_SUFFIXES = ("-fake",)
OFFLINE_PREFIXES = ("stub-",)


def rate(model: Optional[str]) -> Optional[tuple[float, float]]:
    if not model:
        return None
    if model in PINNED:
        return PINNED[model]["input"], PINNED[model]["output"]
    entry = CANDIDATES.get(model)
    if entry and entry.get("verified_on"):
        return entry["input"], entry["output"]
    if model.endswith(OFFLINE_SUFFIXES) or model.startswith(OFFLINE_PREFIXES):
        return 0.0, 0.0
    return None


def cost(model: Optional[str], input_tokens: Optional[int], output_tokens: Optional[int]) -> Optional[float]:
    r = rate(model)
    if r is None or input_tokens is None or output_tokens is None:
        return None
    return input_tokens * r[0] / 1e6 + output_tokens * r[1] / 1e6


def is_offline(model: Optional[str]) -> bool:
    return bool(model) and (model.endswith(OFFLINE_SUFFIXES) or model.startswith(OFFLINE_PREFIXES))
