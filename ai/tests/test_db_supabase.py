"""Supabase arka ucu: ag cagrisi httpx monkeypatch ile sinanir (gercek anahtar yok)."""
import json

import httpx
import pytest

from myosa.common import config, db, session, supabase
from myosa.common import kaynak


class Sahte:
    def __init__(self, govde=None, durum=200):
        self.istekler = []
        self.govde, self.durum = govde, durum

    def post(self, *a, **kw):
        self.istekler.append(("POST", a, kw))
        return httpx.Response(self.durum, json=self.govde, request=httpx.Request("POST", a[0] if a else kw.get("url", "http://x")))


@pytest.fixture
def sb(monkeypatch):
    monkeypatch.setenv("MYOSA_DB_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co/")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "servis-anahtari")
    db.reset_connection()
    sahte = Sahte([])
    monkeypatch.setattr(httpx.Client, "post", lambda self, *a, **kw: sahte.post(*a, **kw))
    return sahte


def test_backend_secimi(monkeypatch):
    monkeypatch.delenv("MYOSA_DB_BACKEND", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    assert config.backend() == "sqlite"
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    assert config.backend() == "sqlite"          # service key yok
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "k")
    assert config.backend() == "supabase"
    monkeypatch.setenv("MYOSA_DB_BACKEND", "sqlite")
    assert config.backend() == "sqlite"


def test_yer_tutucu_cevirme():
    f = db.yer_tutucu_cevir
    assert f("SELECT * FROM t WHERE a=? AND b=?") == "SELECT * FROM t WHERE a=$1 AND b=$2"
    assert f("SELECT '?' AS q, x FROM t WHERE a=?") == "SELECT '?' AS q, x FROM t WHERE a=$1"
    assert f("SELECT 'it''s ?' , ?") == "SELECT 'it''s ?' , $1"
    assert f('SELECT "a?b" FROM t WHERE c=?') == 'SELECT "a?b" FROM t WHERE c=$1'


def test_query_govde_ve_basliklar(sb):
    sb.govde = [{"id": "1", "profil": {"a": 1}}]
    rows = db.query("SELECT * FROM hastalar WHERE id=? AND x=? ;", ("h1", {"k": [1]}))
    assert rows == [{"id": "1", "profil": {"a": 1}}]            # jsonb dict olarak gelir
    (yontem, a, kw), = sb.istekler
    assert a[0] == "https://abc.supabase.co/rest/v1/rpc/ai_sorgu"
    assert kw["json"] == {"sql": "SELECT * FROM hastalar WHERE id=$1 AND x=$2", "params": ["h1", '{"k": [1]}']}
    assert kw["headers"]["apikey"] == "servis-anahtari"
    assert kw["headers"]["Authorization"] == "Bearer servis-anahtari"


def test_execute_ve_insert(sb):
    sb.govde = 1
    assert db.execute("UPDATE t SET a=? WHERE b=?", (1, None)) == 1
    assert sb.istekler[0][1][0].endswith("/rpc/ai_calistir")
    assert sb.istekler[0][2]["json"]["params"] == [1, None]
    i = db.insert("observations", {"patient_id": "p", "kind": "mood", "note": {"a": 1}})
    assert len(i) == 36                                          # uuid4 metni
    govde = sb.istekler[1][2]["json"]
    assert govde["sql"] == "INSERT INTO observations (patient_id, kind, note, id) VALUES ($1, $2, $3, $4)"
    assert govde["params"][3] == i


def test_http_hatasi(sb):
    sb.durum, sb.govde = 400, {"message": "bozuk sql"}
    with pytest.raises(db.DbHatasi, match="bozuk sql"):
        db.query("SELECT 1")


def test_init_schema_supabase_bos(sb):
    db.init_schema()
    assert sb.istekler == []


def test_kaynak_supabase_yazma(sb, monkeypatch):
    monkeypatch.setenv("REFAKAT_PATIENT_ID", "h-1")
    # JWT yok: dogrudan yazma yok
    sb.govde = [{"id": "s1"}]
    assert kaynak.ilac_alindi("s1")["durum"] == "jwt_yok"
    # JWT var: kullanici JWT'siyle RPC
    cagrilar = []
    monkeypatch.setattr(supabase, "rpc", lambda ad, govde=None, jwt=None: cagrilar.append((ad, govde, jwt)) or
                        {"durum": "kaydedildi", "zaman": "2026-12-05T13:45:00+00:00"})
    with session.oturum("h-1", "hasta", user_jwt="JWT"):
        r = kaynak.ilac_alindi("s1", "hasta_buton")
    assert r == {"durum": "kaydedildi", "zaman": "2026-12-05T16:45:00"}
    assert cagrilar == [("ilac_alindi", {"ilac_saati_id": "s1", "kaynak": "hasta_buton"}, "JWT")]
    # acil: service key ile, p_hasta_id verilir
    cagrilar.clear()
    monkeypatch.setattr(supabase, "rpc", lambda ad, govde=None, jwt=None: cagrilar.append((ad, govde, jwt)) or
                        {"olay_id": "o1", "yeni": True})
    assert kaynak.acil_baslat({"neden": "x"}) == {"olay_id": "o1", "yeni": True}
    assert cagrilar == [("acil_durum_baslat", {"tetikleyici": "ai", "kanit": {"neden": "x"}, "p_hasta_id": "h-1"}, None)]


def test_supabase_rpc_ve_kullanici_id(monkeypatch):
    monkeypatch.setenv("MYOSA_DB_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "servis")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "yayin")
    gorulen = {}

    def get(url, headers=None, timeout=None):
        gorulen.update(url=url, headers=headers)
        return httpx.Response(200 if headers["Authorization"] == "Bearer iyi" else 401, json={"id": "u-1"},
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    assert supabase.kullanici_id("iyi") == "u-1"
    assert gorulen["url"] == "https://abc.supabase.co/auth/v1/user"
    assert gorulen["headers"] == {"apikey": "yayin", "Authorization": "Bearer iyi"}
    assert supabase.kullanici_id("kotu") is None
    monkeypatch.setenv("MYOSA_DEV_AUTH", "1")
    supabase.kullanici_id("dev:u-9")          # dev yolu supabase'de kapali: Auth'a gider
    assert gorulen["headers"]["Authorization"] == "Bearer dev:u-9"

    def post(url, json=None, headers=None, timeout=None):
        gorulen.update(url=url, headers=headers, json=json)
        return httpx.Response(400, json={"message": "yetkisiz"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(supabase.SupabaseHatasi, match="yetkisiz"):
        supabase.rpc("ilac_alindi", {"a": 1}, jwt="JWT")
    assert gorulen["headers"]["Authorization"] == "Bearer JWT" and gorulen["headers"]["apikey"] == "yayin"


