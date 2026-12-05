"""Veritabani katmani: tek API, iki arka uc.

* ``supabase``: SUPABASE_URL + SUPABASE_SERVICE_KEY varsa. SQL, REST uzerinden
  ``public.ai_sorgu`` (SELECT) ve ``public.ai_calistir`` (DML) fonksiyonlarina gonderilir.
  Sema migration ile kurulur (supabase/migrations/20261205180000_ai_sema.sql).
* ``sqlite``: yerel gelistirme ve testler. ``init_schema`` iki dosyayi yukler:
  ``data/schema.sql`` (ai tablolari) ve ``data/ortak_sqlite.sql`` (public tablolarin aynasi).

SQL her iki tarafta calisacak sekilde yazilir: ``?`` yer tutucu, ISO-8601 metin tarihler,
sqlite'a ozgu fonksiyon yok. Tablolar semasiz yazilir (``hastalar``, ``persons``);
Postgres tarafinda search_path = ai, public oldugu icin ikisi de cozulur.

Kullanim:
    from myosa.common import db
    rows = db.query("SELECT * FROM persons WHERE patient_id=?", (pid,))
    db.execute("UPDATE persons SET note=? WHERE id=?", (not_, id_))
    db.insert("observations", {"patient_id": pid, "ts": ..., "kind": "mood"})

Parametre tipleri: dict/list -> JSON metni. Postgres'te her parametre METIN literal olur
(quote_nullable) ve tipi baglamdan cikarilir; bu yuzden ai tablolarindaki bayraklar icin
1/0, public boolean kolonlari icin True/False kullanin (sqlite her ikisini de kabul eder).
"""
import json
import sqlite3
import threading
import uuid
from typing import Any, Iterable

import httpx

from . import config

_local = threading.local()
_http_client: httpx.Client | None = None
_http_lock = threading.Lock()
TIMEOUT_S = 15.0


class DbHatasi(RuntimeError):
    """Supabase REST cagrisi basarisiz oldu (HTTP hatasi ya da SQL hatasi)."""


def new_id() -> str:
    return str(uuid.uuid4())


def backend() -> str:
    return config.backend()


# --- SQLite -----------------------------------------------------------------

def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or config.db_path()
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def get_conn() -> sqlite3.Connection:
    """Yalnizca sqlite arka ucu icin (seed, testler)."""
    if backend() != "sqlite":
        raise RuntimeError("get_conn yalnizca sqlite arka ucunda kullanilabilir")
    path = config.db_path()
    conn = getattr(_local, "conn", None)
    if conn is None or getattr(_local, "path", None) != path:
        if conn is not None:
            conn.close()
        conn = connect(path)
        _local.conn, _local.path = conn, path
    return conn


def reset_connection() -> None:
    global _http_client
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
    _local.conn = None
    _local.path = None
    with _http_lock:
        if _http_client is not None:
            _http_client.close()
        _http_client = None


def init_schema(conn: sqlite3.Connection | None = None) -> None:
    """SQLite: ai + ortak tablolari kurar. Supabase: hicbir sey yapmaz (migration kurar)."""
    if conn is None:
        if backend() != "sqlite":
            return
        conn = get_conn()
    conn.executescript(config.SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.executescript(config.ORTAK_SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()


# --- Supabase ---------------------------------------------------------------

def _http() -> httpx.Client:
    global _http_client
    with _http_lock:
        if _http_client is None:
            _http_client = httpx.Client(timeout=TIMEOUT_S)
        return _http_client


def yer_tutucu_cevir(sql: str) -> str:
    """``?`` -> ``$1..$n``. Tek/cift tirnak icindeki ``?`` degismez ('' kacisi desteklenir)."""
    out: list[str] = []
    n = 0
    tirnak: str | None = None
    i = 0
    while i < len(sql):
        c = sql[i]
        if tirnak:
            out.append(c)
            if c == tirnak:
                if i + 1 < len(sql) and sql[i + 1] == tirnak:   # kacisli tirnak
                    out.append(sql[i + 1])
                    i += 1
                else:
                    tirnak = None
        elif c in ("'", '"'):
            tirnak = c
            out.append(c)
        elif c == "?":
            n += 1
            out.append(f"${n}")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _param(v: Any) -> Any:
    if isinstance(v, (dict, list, tuple)):
        return json.dumps(v, ensure_ascii=False, default=str)
    return v


def _rpc(ad: str, sql: str, params: Iterable[Any]) -> Any:
    url, key = config.supabase_url(), config.supabase_service_key()
    if not (url and key):
        raise DbHatasi("SUPABASE_URL / SUPABASE_SERVICE_KEY tanimli degil")
    govde = {"sql": yer_tutucu_cevir(sql).strip().rstrip(";").strip(), "params": [_param(p) for p in params]}
    try:
        r = _http().post(
            f"{url}/rest/v1/rpc/{ad}", json=govde,
            headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
    except httpx.HTTPError as e:
        raise DbHatasi(f"Supabase'e ulasilamadi: {e}") from e
    if r.status_code >= 400:
        try:
            ayrinti = r.json().get("message") or r.text
        except Exception:
            ayrinti = r.text
        raise DbHatasi(f"{ad} basarisiz ({r.status_code}): {ayrinti}")
    return r.json()


# --- Ortak API ----------------------------------------------------------------

def query(sql: str, params: Iterable[Any] = ()) -> list[dict]:
    if backend() == "supabase":
        rows = _rpc("ai_sorgu", sql, params)
        return rows if isinstance(rows, list) else []
    cur = get_conn().execute(sql, tuple(_param(p) for p in params))
    return [dict(r) for r in cur.fetchall()]


def one(sql: str, params: Iterable[Any] = ()) -> dict | None:
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: Iterable[Any] = ()) -> int:
    if backend() == "supabase":
        n = _rpc("ai_calistir", sql, params)
        return int(n or 0)
    conn = get_conn()
    cur = conn.execute(sql, tuple(_param(p) for p in params))
    conn.commit()
    return cur.rowcount


def insert(table: str, row: dict) -> str:
    row = dict(row)
    row.setdefault("id", new_id())
    cols = ", ".join(row)
    qs = ", ".join("?" for _ in row)
    execute(f"INSERT INTO {table} ({cols}) VALUES ({qs})", list(row.values()))
    return row["id"]
