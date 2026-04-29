"""SQLite helpers for the EPR data migration.

Schema:

- ``runs``                   : one row per migrate.py invocation.
- ``id_mappings``            : (object_type, source_id, target_id, match_type, note).
                               match_type ∈ {existing, created, skipped}.
- ``staging_<object>``       : one column per Salesforce field, plus
                               _source_id (PK), _target_id (filled in load),
                               _status, _error.
- ``unresolved``             : records skipped because a parent lookup could
                               not be mapped (object, source_id, missing_field,
                               missing_source_id).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "migration.db"


@contextmanager
def conn():
    c = sqlite3.connect(str(DB_PATH))
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def init_db() -> None:
    """Idempotent schema bootstrap."""
    with conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                command TEXT NOT NULL,
                source_org TEXT,
                target_org TEXT,
                started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                finished_at DATETIME,
                status TEXT DEFAULT 'running',
                summary TEXT
            );

            CREATE TABLE IF NOT EXISTS id_mappings (
                object_type TEXT NOT NULL,
                source_id TEXT NOT NULL,
                target_id TEXT,
                match_type TEXT NOT NULL,
                note TEXT,
                PRIMARY KEY (object_type, source_id)
            );

            CREATE INDEX IF NOT EXISTS idx_id_mappings_target
                ON id_mappings(object_type, target_id);

            CREATE TABLE IF NOT EXISTS unresolved (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER,
                object_type TEXT NOT NULL,
                source_id TEXT NOT NULL,
                missing_field TEXT,
                missing_source_id TEXT,
                detail TEXT,
                FOREIGN KEY (run_id) REFERENCES runs(id)
            );
            """
        )


def start_run(command: str, source: str, target: str) -> int:
    with conn() as c:
        cur = c.execute(
            "INSERT INTO runs(command, source_org, target_org) VALUES (?,?,?)",
            (command, source, target),
        )
        return cur.lastrowid


def finish_run(run_id: int, status: str, summary: dict) -> None:
    with conn() as c:
        c.execute(
            "UPDATE runs SET status=?, summary=?, finished_at=CURRENT_TIMESTAMP WHERE id=?",
            (status, json.dumps(summary, default=str), run_id),
        )


def record_unresolved(
    run_id: int,
    object_type: str,
    source_id: str,
    missing_field: str | None = None,
    missing_source_id: str | None = None,
    detail: str | None = None,
) -> None:
    with conn() as c:
        c.execute(
            """INSERT INTO unresolved(run_id, object_type, source_id,
               missing_field, missing_source_id, detail)
               VALUES(?,?,?,?,?,?)""",
            (run_id, object_type, source_id, missing_field, missing_source_id, detail),
        )


def upsert_mapping(
    object_type: str,
    source_id: str,
    target_id: str | None,
    match_type: str,
    note: str | None = None,
) -> None:
    with conn() as c:
        c.execute(
            """INSERT INTO id_mappings(object_type, source_id, target_id, match_type, note)
               VALUES(?,?,?,?,?)
               ON CONFLICT(object_type, source_id)
               DO UPDATE SET target_id=excluded.target_id,
                             match_type=excluded.match_type,
                             note=excluded.note""",
            (object_type, source_id, target_id, match_type, note),
        )


def get_mapping(object_type: str, source_id: str) -> str | None:
    with conn() as c:
        row = c.execute(
            "SELECT target_id FROM id_mappings WHERE object_type=? AND source_id=?",
            (object_type, source_id),
        ).fetchone()
        return row["target_id"] if row else None


def get_mappings(object_type: str) -> dict[str, str]:
    with conn() as c:
        rows = c.execute(
            "SELECT source_id, target_id FROM id_mappings WHERE object_type=? AND target_id IS NOT NULL",
            (object_type,),
        ).fetchall()
        return {r["source_id"]: r["target_id"] for r in rows}


def reset_object(object_type: str) -> None:
    """Forget mappings + clear staging for the given Salesforce object."""
    table = staging_table(object_type)
    with conn() as c:
        c.execute("DELETE FROM id_mappings WHERE object_type=?", (object_type,))
        c.execute(f"DROP TABLE IF EXISTS {table}")


def staging_table(object_type: str) -> str:
    """SQLite-safe table name for the given Salesforce object name."""
    return "staging_" + object_type.replace("__c", "_c").replace(".", "_")


def stage_records(object_type: str, records: Iterable[dict[str, Any]]) -> int:
    """Replace any existing staging rows for ``object_type``.

    Schema is derived from the first record's keys plus the housekeeping
    columns ``_source_id``, ``_target_id``, ``_status``, ``_error``.
    """
    records = list(records)
    if not records:
        return 0

    table = staging_table(object_type)
    fields = sorted({k for r in records for k in r.keys() if k != "Id"})
    cols_sql = ", ".join([f'"{f}" TEXT' for f in fields])

    with conn() as c:
        c.execute(f"DROP TABLE IF EXISTS {table}")
        c.execute(
            f"""CREATE TABLE {table} (
                _source_id TEXT PRIMARY KEY,
                _target_id TEXT,
                _status TEXT DEFAULT 'pending',
                _error TEXT,
                {cols_sql}
            )"""
        )
        col_list = ", ".join(['"_source_id"'] + [f'"{f}"' for f in fields])
        placeholders = ", ".join(["?"] * (len(fields) + 1))
        for r in records:
            row = [r.get("Id")] + [
                None if (v := r.get(f)) is None else str(v) for f in fields
            ]
            c.execute(
                f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})", row
            )
    return len(records)


def staged_rows(object_type: str) -> list[sqlite3.Row]:
    table = staging_table(object_type)
    with conn() as c:
        try:
            return list(c.execute(f"SELECT * FROM {table}").fetchall())
        except sqlite3.OperationalError:
            return []


def mark_staged(
    object_type: str,
    source_id: str,
    target_id: str | None,
    status: str,
    error: str | None = None,
) -> None:
    table = staging_table(object_type)
    with conn() as c:
        c.execute(
            f"""UPDATE {table}
                SET _target_id=?, _status=?, _error=?
                WHERE _source_id=?""",
            (target_id, status, error, source_id),
        )


def stats(object_type: str) -> dict[str, int]:
    table = staging_table(object_type)
    with conn() as c:
        try:
            rows = c.execute(
                f"SELECT _status AS s, COUNT(*) AS c FROM {table} GROUP BY _status"
            ).fetchall()
        except sqlite3.OperationalError:
            return {}
    return {r["s"]: r["c"] for r in rows}


init_db()
