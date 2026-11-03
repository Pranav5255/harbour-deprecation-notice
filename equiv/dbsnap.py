"""Per-case database snapshots, stored as a delta against the seed.

A run keeps, for every case, the rows its tool calls added or changed. Seed plus delta rebuilds the
case's final database exactly (Harbour's tools never delete), so the official goal scorer can be
rerun on it later without a model call, and without storing 180 full databases per repeat.
"""
from __future__ import annotations

import sqlite3
from functools import lru_cache
from typing import Any

from . import paths  # noqa: F401
from harbour.backend import SCHEMA
from harbour.seed_data import load_seed

KEYS = {"customers": "customer_id", "loans": "loan_id", "payments": "payment_id", "disputes": "dispute_id",
        "documents": "document_id", "fees": "fee_id"}


@lru_cache(maxsize=1)
def _seed_rows() -> dict[str, dict[str, dict[str, Any]]]:
    conn = fresh()
    try:
        return {t: {r[k]: r for r in _rows(conn, t)} for t, k in KEYS.items()}
    finally:
        conn.close()


def _rows(conn: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    conn.row_factory = sqlite3.Row
    return [dict(r) for r in conn.execute(f"SELECT * FROM {table}")]


def fresh() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    load_seed(conn, paths.SEED)
    return conn


def delta(conn: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """Rows that differ from the seed, by primary key."""
    seed = _seed_rows()
    out: dict[str, list[dict[str, Any]]] = {}
    for table, key in KEYS.items():
        changed = [r for r in _rows(conn, table) if seed[table].get(r[key]) != r]
        if changed:
            out[table] = changed
    return out


def rebuild(delta_rows: dict[str, list[dict[str, Any]]], audit_rows: list[dict[str, Any]] | None = None) -> sqlite3.Connection:
    """Seed + delta (+ audit rows) as an in-memory database."""
    conn = fresh()
    for table, rows in delta_rows.items():
        for row in rows:
            cols = ", ".join(row)
            marks = ", ".join("?" for _ in row)
            conn.execute(f"INSERT OR REPLACE INTO {table} ({cols}) VALUES ({marks})", tuple(row.values()))
    for row in audit_rows or []:
        conn.execute("INSERT INTO audit_log (case_id, ts_ms, actor, tool, args_json, result_json, ok, error)"
                     " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (row["case_id"], row["ts_ms"], row["actor"], row["tool"], row["args_json"],
                      row["result_json"], row["ok"], row["error"]))
    conn.commit()
    return conn
