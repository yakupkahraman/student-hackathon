"""Ortak test duzeni: her test kendi gecici veritabaninda, sabit saatte ve
'sistem' rolunde calisir. Rol veya saat degistirmek icin monkeypatch.setenv kullanin."""
import json
import os
import sys

import pytest

from myosa.common import db

PATIENT_ID = "p-ayse"


@pytest.fixture(autouse=True)
def refakat_env(tmp_path, monkeypatch):
    dbfile = tmp_path / "test.db"
    monkeypatch.setenv("REFAKAT_DB_PATH", str(dbfile))
    monkeypatch.setenv("REFAKAT_PATIENT_ID", PATIENT_ID)
    monkeypatch.setenv("REFAKAT_AGENT_ROLE", "sistem")
    monkeypatch.setenv("REFAKAT_CONVERSATION_ID", "test-conv")
    monkeypatch.setenv("REFAKAT_NOW", "2026-12-05T16:45:00")
    db.reset_connection()
    db.init_schema()
    db.insert("patients", {
        "id": PATIENT_ID, "pseudonym": "A.T.", "display_name": "Ayşe Teyze", "birth_year": 1948,
        "profile": json.dumps({"meslek": "emekli terzi", "sevdikleri": ["eski şarkılar", "dikiş", "çay"]}, ensure_ascii=False),
        "home_lat": 41.0505, "home_lon": 28.9938, "home_address": "Yıldız Mah. Çınar Sok. No:5, Beşiktaş",
        "safe_radius_m": 300, "created_at": "2026-11-10T10:00:00",
    })
    yield dbfile
    db.reset_connection()


@pytest.fixture
def as_role(monkeypatch):
    def _set(role: str):
        monkeypatch.setenv("REFAKAT_AGENT_ROLE", role)
    return _set
