"""Ortak test duzeni: her test kendi gecici SQLite veritabaninda, sabit saatte ve
'sistem' rolunde calisir. Rol veya saat degistirmek icin monkeypatch.setenv kullanin.

Demo hasta (Ayse Yilmaz) ortak tablolarin SQLite aynasina myosa.data.ortak_demo.demo_ekle ile yazilir.
"""
import pytest

from myosa.common import db
from myosa.data.ortak_demo import HASTA_ID, demo_ekle

PATIENT_ID = HASTA_ID


@pytest.fixture(autouse=True)
def refakat_env(tmp_path, monkeypatch):
    dbfile = tmp_path / "test.db"
    # Gelistirici ortaminda gercek Supabase anahtari olsa bile testler her zaman SQLite kullanir.
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "SUPABASE_PUBLISHABLE_KEY", "MYOSA_USER_JWT", "MYOSA_DEV_AUTH"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("MYOSA_DB_BACKEND", "sqlite")
    monkeypatch.setenv("REFAKAT_DB_PATH", str(dbfile))
    monkeypatch.setenv("REFAKAT_PATIENT_ID", PATIENT_ID)
    monkeypatch.setenv("REFAKAT_AGENT_ROLE", "sistem")
    monkeypatch.setenv("REFAKAT_CONVERSATION_ID", "test-conv")
    monkeypatch.setenv("REFAKAT_NOW", "2026-12-05T16:45:00")
    db.reset_connection()
    db.init_schema()
    demo_ekle(PATIENT_ID)
    yield dbfile
    db.reset_connection()


@pytest.fixture
def as_role(monkeypatch):
    def _set(role: str):
        monkeypatch.setenv("REFAKAT_AGENT_ROLE", role)
    return _set
