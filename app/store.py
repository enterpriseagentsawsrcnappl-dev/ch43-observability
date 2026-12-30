"""Record store. MemoryStore for tests and demos; PostgresStore for the compose stack.

One table, `records(kind, id, data jsonb)`, keeps the project small. Record kinds:
run (one agent run) and event (one step of a run, keyed by run id and sequence number).
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Protocol


class Store(Protocol):
    def put(self, kind: str, record: dict[str, Any]) -> dict[str, Any]: ...
    def insert_if_absent(self, kind: str, record_id: str, record: dict[str, Any]) -> bool: ...
    def get(self, kind: str, record_id: str) -> dict[str, Any] | None: ...
    def list(self, kind: str) -> list[dict[str, Any]]: ...


class MemoryStore:
    def __init__(self) -> None:
        self._data: dict[tuple[str, str], dict[str, Any]] = {}

    def put(self, kind: str, record: dict[str, Any]) -> dict[str, Any]:
        rec = dict(record)
        rec.setdefault("id", str(uuid.uuid4()))
        self._data[(kind, rec["id"])] = rec
        return dict(rec)

    def insert_if_absent(self, kind: str, record_id: str, record: dict[str, Any]) -> bool:
        key = (kind, record_id)
        if key in self._data:
            return False
        rec = dict(record)
        rec["id"] = record_id
        self._data[key] = rec
        return True

    def get(self, kind: str, record_id: str) -> dict[str, Any] | None:
        rec = self._data.get((kind, record_id))
        return dict(rec) if rec else None

    def list(self, kind: str) -> list[dict[str, Any]]:
        return [dict(v) for (k, _), v in self._data.items() if k == kind]


class PostgresStore:
    """Stores records as JSONB. Creates its table on first use. Exercised by the compose stack."""

    def __init__(self, database_url: str) -> None:
        import psycopg

        self._conn = psycopg.connect(database_url, autocommit=True)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS records ("
            " kind text NOT NULL, id text NOT NULL, data jsonb NOT NULL,"
            " created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (kind, id))"
        )

    def put(self, kind: str, record: dict[str, Any]) -> dict[str, Any]:
        rec = dict(record)
        rec.setdefault("id", str(uuid.uuid4()))
        self._conn.execute(
            "INSERT INTO records (kind, id, data) VALUES (%s, %s, %s::jsonb) "
            "ON CONFLICT (kind, id) DO UPDATE SET data = EXCLUDED.data",
            (kind, rec["id"], json.dumps(rec)),
        )
        return rec

    def insert_if_absent(self, kind: str, record_id: str, record: dict[str, Any]) -> bool:
        rec = dict(record)
        rec["id"] = record_id
        cur = self._conn.execute(
            "INSERT INTO records (kind, id, data) VALUES (%s, %s, %s::jsonb) ON CONFLICT (kind, id) DO NOTHING",
            (kind, record_id, json.dumps(rec)),
        )
        return cur.rowcount == 1

    def get(self, kind: str, record_id: str) -> dict[str, Any] | None:
        row = self._conn.execute("SELECT data FROM records WHERE kind = %s AND id = %s", (kind, record_id)).fetchone()
        return row[0] if row else None

    def list(self, kind: str) -> list[dict[str, Any]]:
        rows = self._conn.execute("SELECT data FROM records WHERE kind = %s ORDER BY created_at", (kind,)).fetchall()
        return [r[0] for r in rows]


def build_store(database_url: str | None) -> Store:
    return PostgresStore(database_url) if database_url else MemoryStore()
