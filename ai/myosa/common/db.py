"""Veritabani katmani. Yerelde SQLite; ayni SQL Supabase/Postgres ile uyumlu tutulur.

Kullanim:
    from myosa.common import db
    rows = db.query("SELECT * FROM persons WHERE patient_id=?", (pid,))
    db.execute("INSERT ...", (...))
"""
import json
import sqlite3
import threading
import uuid
from typing import Any, Iterable

from . import config

_local = threading.local()


def new_id() -> str:
    return str(uuid.uuid4())


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or config.db_path()
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def get_conn() -> sqlite3.Connection:
    path = config.db_path()
    conn = getattr(_local, "conn", None)
    if conn is None or getattr(_local, "path", None) != path:
        conn = connect(path)
        _local.conn, _local.path = conn, path
    return conn


def reset_connection() -> None:
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
    _local.conn = None
    _local.path = None


def init_schema(conn: sqlite3.Connection | None = None) -> None:
    conn = conn or get_conn()
    conn.executescript(config.SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()


def query(sql: str, params: Iterable[Any] = ()) -> list[dict]:
    cur = get_conn().execute(sql, tuple(params))
    return [dict(r) for r in cur.fetchall()]


def one(sql: str, params: Iterable[Any] = ()) -> dict | None:
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: Iterable[Any] = ()) -> int:
    conn = get_conn()
    cur = conn.execute(sql, tuple(params))
    conn.commit()
    return cur.rowcount


def insert(table: str, row: dict) -> str:
    row = dict(row)
    row.setdefault("id", new_id())
    cols = ", ".join(row)
    qs = ", ".join("?" for _ in row)
    vals = [json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for v in row.values()]
    execute(f"INSERT INTO {table} ({cols}) VALUES ({qs})", vals)
    return row["id"]
