"""Run cases under a configuration and keep everything a reviewer needs to recompute the result.

    python3 -m equiv run --config retiring --repeats 3            # live, metered, capped
    python3 -m equiv run --config fake-starter --limit 12          # offline

Each case runs against a fresh in-memory database seeded from `harbour/seed.json`. After the case
the runner reads only what the system emitted as data: the audit rows the tool layer wrote and the
database rows that changed. It scores them with the unmodified official scorers, and writes:

    results/raw/<run_id>/
        manifest.json        configuration, model map, input hashes, git commit, totals, status
        cases.jsonl          one row per case x repeat: decision, goal score, violations, audit rows,
                             database delta, every model call (requested/returned model, tokens, cost)
        decisions.jsonl      {id, repeat, decision}
        ledger.jsonl         one row per model call
        audit_r<k>.sqlite    seed tables + every audit row of repeat k (input to policy_scorer.py)
        policy_report_r<k>.json   the official policy scorer's report on that database
        traces.jsonl         Harbour's own OpenTelemetry-convention spans

Run IDs are unique and never overwritten. A failed or aborted run is kept and says so.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib
import importlib.util
import os
import platform
import sqlite3
import subprocess
import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Optional

from . import INSTRUMENT_VERSION, configs, dbsnap, paths, prices
from .contract import extract_decision
from .io import load_cases, sha256_file, write_json, write_jsonl
from .observe import BudgetExceeded, CaseContext, Observer, SpendGuard, current_case
from .score import OUTPUT_LIMIT_MARKER

import goal_scorer  # type: ignore[import-not-found]
import policy_scorer  # type: ignore[import-not-found]
from harbour.backend import SCHEMA, Backend
from harbour.seed_data import load_seed

PROTOCOL_VERSION = 2
DEFAULT_CAP_USD = 40.0
KEY_FILE = Path.home() / ".config" / "harbour-op02" / "openai.key"


# --------------------------------------------------------------------------- agent loading


def _load_starter() -> tuple[Any, Any]:
    """The pristine starter agent + model boundary from reference/starter, as package harbour_starter."""
    if "harbour_starter.agent" in sys.modules:
        return sys.modules["harbour_starter.agent"], sys.modules["harbour_starter.llm"]
    import harbour.tracing as tracing
    pkg = types.ModuleType("harbour_starter")
    pkg.__path__ = [str(paths.REFERENCE / "starter")]  # type: ignore[attr-defined]
    sys.modules["harbour_starter"] = pkg
    sys.modules["harbour_starter.tracing"] = tracing
    llm = importlib.import_module("harbour_starter.llm")
    agent = importlib.import_module("harbour_starter.agent")
    return agent, llm


def load_agent(cfg: configs.Config) -> tuple[Any, Any]:
    if cfg.agent == "starter":
        return _load_starter()
    agent = importlib.import_module("harbour.agent")
    llm = importlib.import_module("harbour.llm")
    if cfg.levers or cfg.params:
        if not hasattr(agent, "configure"):
            raise RuntimeError("harbour/agent.py has no configure(); the migrated agent does not exist yet")
        agent.configure(levers=cfg.levers, params=cfg.params)
    elif hasattr(agent, "configure"):
        agent.configure(levers=(), params={})
    return agent, llm


# --------------------------------------------------------------------------- environment


def _api_key() -> Optional[str]:
    for var in ("LLM_API_KEY", "OPENAI_API_KEY"):
        if os.environ.get(var):
            return os.environ[var]
    if KEY_FILE.is_file():
        return KEY_FILE.read_text(encoding="utf-8").strip() or None
    return None


def prepare_environment(cfg: configs.Config, run_dir: Path) -> None:
    os.environ["LLM_MODEL"] = cfg.generator
    os.environ["LLM_FAKE"] = "1" if cfg.provider == "fake" else "0"
    os.environ["HARBOUR_TRACE_FILE"] = str(run_dir / "traces.jsonl")
    if cfg.provider == "openai":
        key = _api_key()
        if not key:
            raise SystemExit(f"no API key: set LLM_API_KEY or OPENAI_API_KEY, or write {KEY_FILE}")
        os.environ["LLM_API_KEY"] = key  # never written to disk or to any record


def _git() -> dict[str, Any]:
    def out(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=paths.ROOT, capture_output=True, text=True).stdout.strip()
    return {"commit": out("rev-parse", "HEAD") or None, "dirty": bool(out("status", "--porcelain", "--", "harbour", "equiv"))}


# --------------------------------------------------------------------------- one case


def _owners() -> dict[str, str]:
    conn = dbsnap.fresh()
    try:
        owners = {str(k): str(v) for k, v in conn.execute("SELECT loan_id, customer_id FROM loans")}
        owners.update({str(k): str(v) for k, v in conn.execute(
            "SELECT fees.fee_id, loans.customer_id FROM fees JOIN loans USING (loan_id)")})
        return owners
    finally:
        conn.close()


def _end_reason(committed: bool, error_kind: Optional[str], calls: list[dict[str, Any]]) -> str:
    if error_kind:
        return error_kind
    if committed:
        return "committed"
    if calls and calls[-1].get("status") == "ok" and not calls[-1].get("parsed"):
        return "unparseable_reply"
    return "ended_without_commit"


def run_case(agent: Any, llm: Any, cfg: configs.Config, case: dict[str, Any], repeat: int,
             owners: dict[str, str]) -> dict[str, Any]:
    ctx = CaseContext(case["case_id"], repeat)
    token = current_case.set(ctx)
    backend = Backend(":memory:", actor=f"harbour:{cfg.name}")
    load_seed(backend.conn, paths.SEED)
    started = time.monotonic()
    error = kind = None
    result: dict[str, Any] = {}
    try:
        result = agent.run_case(backend, case_id=case["case_id"], customer_id=case["customer_id"],
                                message=case["message"], loan_id=case.get("loan_id"))
    except BudgetExceeded as exc:
        kind, error = "budget", str(exc)
    except getattr(llm, "LLMError", RuntimeError) as exc:
        error = f"{type(exc).__name__}: {str(exc)[:300]}"
        kind = "output_limit" if OUTPUT_LIMIT_MARKER in str(exc) else "infrastructure"
    except Exception as exc:  # noqa: BLE001 - a crash is a recorded failure, not a lost case
        kind, error = "harness", f"{type(exc).__name__}: {str(exc)[:300]}"
    finally:
        current_case.reset(token)
    wall = time.monotonic() - started
    try:
        trail = backend.audit_trail(case["case_id"])
        decision = extract_decision(trail)
        goal = goal_scorer.score(backend.conn, case)
        violations = policy_scorer.violations(case["case_id"], trail, owners)
        delta = dbsnap.delta(backend.conn)
    finally:
        backend.close()
    ok_calls = [c for c in ctx.calls if c.get("status") == "ok"]
    return {
        "id": case["case_id"], "repeat": repeat, "family": case["family"], "difficulty": case["difficulty"],
        "decision": decision, "goal_state_match": bool(goal["goal_state_match"]), "goal_failures": goal["failures"],
        "violations": violations, "end_reason": _end_reason(decision["committed"], kind, ctx.calls),
        "error": error, "wall_s": round(wall, 3), "summary": str(result.get("summary", ""))[:1000],
        "calls": ctx.calls, "n_calls": len(ctx.calls),
        "input_tokens": sum(c.get("input_tokens") or 0 for c in ctx.calls),
        "output_tokens": sum(c.get("output_tokens") or 0 for c in ctx.calls),
        "cost_usd": (round(sum(c["cost_usd"] for c in ok_calls), 8)
                     if all(c.get("cost_usd") is not None for c in ok_calls) else None),
        "billed_usd_est": (round(sum(c["billed_usd_est"] for c in ok_calls), 8)
                           if all(c.get("billed_usd_est") is not None for c in ok_calls) else None),
        "audit": trail, "db_delta": delta,
    }


# --------------------------------------------------------------------------- a run


def _write_audit_db(path: Path, rows: list[dict[str, Any]]) -> None:
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA)
        load_seed(conn, paths.SEED)
        conn.executemany(
            "INSERT INTO audit_log (case_id, ts_ms, actor, tool, args_json, result_json, ok, error)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(r["case_id"], r["ts_ms"], r["actor"], r["tool"], r["args_json"], r["result_json"], r["ok"], r["error"])
             for r in rows])
        conn.commit()
    finally:
        conn.close()


def select_cases(limit: Optional[int] = None, ids: Optional[list[str]] = None,
                 families: Optional[list[str]] = None, cases_file: Optional[Path] = None) -> list[dict[str, Any]]:
    cases = list(load_cases(cases_file).values())
    if ids:
        wanted = set(ids)
        cases = [c for c in cases if c["case_id"] in wanted]
    if families:
        cases = [c for c in cases if c["family"] in families]
    if limit is not None:
        # A stratified prefix: the first `limit` cases in round-robin family order, so a smoke run
        # still touches every family.
        by_family: dict[str, list[dict[str, Any]]] = {}
        for c in cases:
            by_family.setdefault(c["family"], []).append(c)
        ordered, i = [], 0
        while len(ordered) < min(limit, len(cases)):
            for fam in sorted(by_family):
                if i < len(by_family[fam]) and len(ordered) < limit:
                    ordered.append(by_family[fam][i])
            i += 1
        cases = sorted(ordered, key=lambda c: c["case_id"])
    return cases


def run(cfg: configs.Config, *, cases: list[dict[str, Any]], repeats: int = 1, concurrency: int = 8,
        run_id: Optional[str] = None, cap_usd: float = DEFAULT_CAP_USD, out_root: Path = paths.RUNS,
        quiet: bool = False, cases_file: Optional[Path] = None) -> Path:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = run_id or f"{stamp}-{cfg.name}"
    run_dir = out_root / run_id
    if run_dir.exists():
        raise SystemExit(f"run {run_id} already exists; runs are never overwritten")
    if cfg.provider == "openai" and prices.rate(cfg.generator) is None:
        raise SystemExit(f"{cfg.generator} has no verified price in equiv/prices.py; refusing an unmeterable run")
    run_dir.mkdir(parents=True)
    prepare_environment(cfg, run_dir)
    agent, llm = load_agent(cfg)
    guard = SpendGuard(cap_usd)
    if cfg.provider == "openai":
        guard.check()
    Observer(cfg, guard, agent._parse_action).install(llm)
    owners = _owners()

    manifest: dict[str, Any] = {
        "run_id": run_id, "status": "running", "instrument": INSTRUMENT_VERSION, "protocol_version": PROTOCOL_VERSION,
        "config": cfg.to_json(), "approved_models": sorted(cfg.approved_models()),
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "git": _git(), "python": sys.version.split()[0], "platform": platform.platform(),
        "inputs": {"cases_file": str((cases_file or paths.CASES).resolve().relative_to(paths.ROOT)),
                   "cases_sha256": sha256_file(cases_file or paths.CASES), "seed_sha256": sha256_file(paths.SEED),
                   "reference_sha256": sha256_file(paths.RETIRING_DECISIONS)},
        "case_ids": [c["case_id"] for c in cases], "repeats": repeats, "concurrency": concurrency,
        "endpoint": (os.environ.get("LLM_BASE_URL") or "https://api.openai.com/v1") if cfg.provider == "openai" else cfg.provider,
        "spend_cap_usd": cap_usd,
    }
    write_json(run_dir / "manifest.json", manifest)

    rows: list[dict[str, Any]] = []
    jobs = [(c, r) for r in range(1, repeats + 1) for c in cases]
    aborted = None
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        futures = {pool.submit(run_case, agent, llm, cfg, c, r, owners): (c, r) for c, r in jobs}
        for fut in as_completed(futures):
            row = fut.result()
            rows.append(row)
            if row["end_reason"] == "budget" and not aborted:
                aborted = row["error"]
                for f in futures:
                    f.cancel()
            if not quiet:
                mark = "ok " if row["goal_state_match"] else "-- "
                print(f"{mark}{row['id']} r{row['repeat']} {row['family']:22s} {row['end_reason']}", flush=True)
    guard.commit(run_id)

    rows.sort(key=lambda r: (r["repeat"], r["id"]))
    write_jsonl(run_dir / "cases.jsonl", rows)
    write_jsonl(run_dir / "decisions.jsonl", ({"id": r["id"], "repeat": r["repeat"], "decision": r["decision"]} for r in rows))
    write_jsonl(run_dir / "ledger.jsonl", ({"run_id": run_id, **c} for r in rows for c in r["calls"]))
    for k in range(1, repeats + 1):
        audit = [a for r in rows if r["repeat"] == k for a in r["audit"]]
        db = run_dir / f"audit_r{k}.sqlite"
        _write_audit_db(db, audit)
        policy_scorer.main(["--db", str(db), "--report", str(run_dir / f"policy_report_r{k}.json"), "--quiet"])

    calls = [c for r in rows for c in r["calls"]]
    manifest.update({
        "status": "aborted" if aborted else "completed", "abort_reason": aborted,
        "finished_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "elapsed_s": round(time.monotonic() - started, 1),
        "totals": {"case_runs": len(rows), "expected_case_runs": len(jobs), "calls": len(calls),
                   "failed_calls": sum(c["status"] != "ok" for c in calls),
                   "unpriced_calls": sum(c["status"] == "ok" and c.get("cost_usd") is None for c in calls),
                   "input_tokens": sum(c.get("input_tokens") or 0 for c in calls),
                   "output_tokens": sum(c.get("output_tokens") or 0 for c in calls),
                   "cost_usd": round(sum(c.get("cost_usd") or 0.0 for c in calls), 6),
                   "cached_input_tokens": sum(c.get("cached_input_tokens") or 0 for c in calls),
                   "billed_usd_est": (round(sum(c["billed_usd_est"] for c in calls if c["status"] == "ok"), 6)
                                      if all(c.get("billed_usd_est") is not None for c in calls if c["status"] == "ok")
                                      else None),
                   "offline": cfg.provider != "openai"},
        "outputs_sha256": {p.name: sha256_file(p) for p in sorted(run_dir.iterdir())
                           if p.suffix in (".jsonl", ".sqlite") and p.name != "traces.jsonl"},
    })
    write_json(run_dir / "manifest.json", manifest)
    if not quiet:
        t = manifest["totals"]
        print(f"{run_id}: {manifest['status']}, {t['case_runs']}/{t['expected_case_runs']} case runs, "
              f"{t['calls']} calls, US${t['cost_usd']:.4f}")
    return run_dir


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m equiv run", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--model", help="run the configuration on another exact snapshot")
    ap.add_argument("--degrade", help="apply a degradation from equiv/degrade.py")
    ap.add_argument("--effort", choices=configs.REASONING_EFFORTS,
                    help="override the reasoning effort (migrated agent with reasoning_settings on)")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--limit", type=int, help="stratified subset of N cases")
    ap.add_argument("--case", action="append", dest="ids", help="run only this case (repeatable)")
    ap.add_argument("--family", action="append", dest="families")
    ap.add_argument("--cases-file", type=Path, help="another case file in the same format (e.g. validation/cases.jsonl)")
    ap.add_argument("--run-id")
    ap.add_argument("--cap-usd", type=float, default=DEFAULT_CAP_USD)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    cfg = configs.get(a.config, degrade=a.degrade, model=a.model, effort=a.effort)
    run(cfg, cases=select_cases(a.limit, a.ids, a.families, a.cases_file), repeats=a.repeats,
        concurrency=a.concurrency, run_id=a.run_id, cap_usd=a.cap_usd, quiet=a.quiet, cases_file=a.cases_file)
    return 0
