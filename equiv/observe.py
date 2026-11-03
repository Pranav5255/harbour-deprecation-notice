"""The model-call observer: every call the agent makes passes through here during a run.

It wraps the agent's model boundary (`llm.complete`) without changing the agent. Per call it
records the case, the requested and *returned* model identifiers, token usage, wall time, finish
reason and whether the reply parsed as an action; it prices the call from the returned identifier
at uncached list price (the benchmark cost) and, from the cached-token count the provider reports,
estimates what the provider actually bills;
it applies a deliberate degradation when one is configured; and it enforces the spend cap before
any call leaves the process.

The ledger this produces is for development. The board reads cost from its own gateway ledger; so
can we, by pointing LLM_BASE_URL at the vendored gateway (see RUNBOOK.md).
"""
from __future__ import annotations

import contextvars
import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from . import degrade, paths, prices, stub_model
from .configs import Config


class BudgetExceeded(RuntimeError):
    """Raised before a call that would run past the spend cap. The run stops; nothing is lost."""


@dataclass
class CaseContext:
    case_id: str
    repeat: int
    calls: list[dict[str, Any]] = field(default_factory=list)


current_case: contextvars.ContextVar[Optional[CaseContext]] = contextvars.ContextVar("equiv_case", default=None)


class SpendGuard:
    """Cumulative spend across all live runs, persisted in results/spend.json."""

    def __init__(self, cap_usd: float, path: Path = paths.RESULTS / "spend.json") -> None:
        self.cap = cap_usd
        self.path = path
        self._lock = threading.Lock()
        data = json.loads(path.read_text()) if path.is_file() else {}
        self.spent = float(data.get("spent_usd", 0.0))
        self.runs: dict[str, float] = dict(data.get("runs", {}))
        self.run_spend = 0.0

    def check(self, reserve: float = 0.0) -> None:
        with self._lock:
            if self.spent + self.run_spend + reserve > self.cap:
                raise BudgetExceeded(f"spend cap US${self.cap:.2f} reached "
                                     f"(spent {self.spent + self.run_spend:.4f})")

    def add(self, usd: float) -> None:
        with self._lock:
            self.run_spend += usd

    def commit(self, run_id: str) -> None:
        if self.run_spend == 0.0:
            return
        with self._lock:
            self.runs[run_id] = round(self.runs.get(run_id, 0.0) + self.run_spend, 6)
            self.spent = round(self.spent + self.run_spend, 6)
            self.run_spend = 0.0
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"cap_usd": self.cap, "spent_usd": self.spent,
                                             "runs": self.runs}, indent=2, sort_keys=True) + "\n")


class Observer:
    def __init__(self, cfg: Config, guard: SpendGuard, parse_action: Callable[[str], Any]) -> None:
        self.cfg = cfg
        self.guard = guard
        self.parse_action = parse_action
        rate = prices.rate(cfg.generator) if cfg.provider == "openai" else (0.0, 0.0)
        # A worst-case reservation per call so concurrent calls cannot jointly overshoot the cap.
        self.reserve = 0.0 if not rate else (30_000 * rate[0] + 2_000 * rate[1]) / 1e6
        self._local = threading.local()

    def _capture_cache(self, llm_module: Any) -> None:
        """Wrap the client's response normaliser to read `usage.prompt_tokens_details.cached_tokens`,
        which both clients drop. The vendored starter file is not edited: only its module attribute
        is replaced in this process, the same way `complete` is."""
        normalise = getattr(llm_module, "_normalise", None)
        if normalise is None:
            return
        local = self._local

        def _normalise(raw: dict, model: str) -> dict:
            details = ((raw or {}).get("usage") or {}).get("prompt_tokens_details") or {}
            local.cached = details.get("cached_tokens")
            return normalise(raw, model)

        llm_module._normalise = _normalise

    def install(self, llm_module: Any) -> Callable[..., Any]:
        original = llm_module.complete
        self._capture_cache(llm_module)

        def complete(messages: list[dict], *, max_tokens: int = 800, tools: list | None = None, **extra: Any) -> dict:
            ctx = current_case.get()
            self.guard.check(self.reserve)
            outgoing = degrade.mutate_messages(messages, self.cfg.degrade)
            started = time.monotonic()
            record: dict[str, Any] = {"case_id": ctx.case_id if ctx else None,
                                      "repeat": ctx.repeat if ctx else None,
                                      "requested_model": self.cfg.generator}
            self._local.cached = None
            try:
                if self.cfg.provider == "stub":
                    result = stub_model.complete(outgoing, case_id=ctx.case_id, model=self.cfg.generator)
                else:
                    result = original(outgoing, max_tokens=max_tokens, tools=tools, **extra)
            except Exception as exc:
                record.update(status="failed_call", error=f"{type(exc).__name__}: {str(exc)[:300]}",
                              latency_s=round(time.monotonic() - started, 3), returned_model=None,
                              input_tokens=None, output_tokens=None, cached_input_tokens=None,
                              cost_usd=0.0, billed_usd_est=None)
                if ctx:
                    ctx.calls.append(record)
                raise
            result = degrade.mutate_result(result, self.cfg.degrade)
            usage = result.get("usage") or {}
            returned = result.get("model")
            usd = prices.cost(returned, usage.get("input_tokens"), usage.get("output_tokens"))
            if usd is None:  # unpriced (for example a drifted identity): bound it at the requested rate
                fallback = prices.cost(self.cfg.generator, usage.get("input_tokens"), usage.get("output_tokens"))
                self.guard.add(fallback or 0.0)
            else:
                self.guard.add(usd)
            content = result.get("content") or ""
            cached = getattr(self._local, "cached", None)
            billed = prices.billed_cost(returned, usage.get("input_tokens"), cached, usage.get("output_tokens"))
            record.update(status="ok", returned_model=returned, finish_reason=result.get("finish_reason"),
                          input_tokens=usage.get("input_tokens"), output_tokens=usage.get("output_tokens"),
                          reasoning_tokens=usage.get("reasoning_tokens"), cached_input_tokens=cached,
                          cost_usd=None if usd is None else round(usd, 8),
                          billed_usd_est=None if billed is None else round(billed, 8),
                          latency_s=round(time.monotonic() - started, 3),
                          parsed=self.parse_action(content) is not None, reply=content[:2000])
            if ctx:
                ctx.calls.append(record)
            return result

        llm_module.complete = complete
        return original
