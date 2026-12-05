"""Servis testleri (FastAPI TestClient): kimlik, /chat sozlesmesi, /events islemleri, eski uclarin kapali olmasi.
Kimlik: MYOSA_DEV_AUTH=1 ve 'Bearer dev:<user_id>' (kullanicilar ortak_demo sabitleri). LLM gerektiren testler
test_ajanlar'daki sahte LLM'i kullanir."""
import json

import pytest
from fastapi.testclient import TestClient

from myosa.common import config, db, kaynak, session
from myosa.data.ortak_demo import AHMET_USER, AYSE_USER, ZEYNEP_USER
from myosa.service import app as app_mod
from myosa.service import olaylar
from tests.conftest import PATIENT_ID as PID
from tests.test_ajanlar import fake_server  # noqa: F401  (fixture)

ZAMAN = "2026-12-05T16:45:00+03:00"
SECRET = "test-gizli"


@pytest.fixture
def istemci(monkeypatch):
    monkeypatch.setenv("MYOSA_DEV_AUTH", "1")
    return TestClient(app_mod.app)


def H(user: str) -> dict:
    return {"Authorization": f"Bearer dev:{user}"}


def chat(c, metin, user=AYSE_USER, rol="hasta", **ek):
    return c.post("/chat", headers=H(user), json={"rol": rol, "metin": metin, "istemci_zamani": ZAMAN, **ek})


def kayit(kayit_id: str) -> dict:
    r = db.one("SELECT * FROM kayitlar WHERE id=?", (kayit_id,))
    r["yapilandirilmis"] = json.loads(r["yapilandirilmis"])
    return r


# ---------------------------------------------------------------- kimlik
def test_chat_jwt_yok_401(istemci):
    r = istemci.post("/chat", json={"rol": "hasta", "metin": "Merhaba"})
    assert r.status_code == 401 and "hata" in r.json()


def test_chat_gecersiz_jwt_401(istemci, monkeypatch):
    assert istemci.post("/chat", headers={"Authorization": "Bearer abc"}, json={"rol": "hasta", "metin": "x"}).status_code == 401
    assert istemci.post("/chat", headers={"Authorization": "Token dev:x"}, json={"rol": "hasta", "metin": "x"}).status_code == 401
    monkeypatch.delenv("MYOSA_DEV_AUTH")                    # dev kimligi kapaliyken dev: belirteci gecmez
    assert istemci.post("/chat", headers=H(AYSE_USER), json={"rol": "hasta", "metin": "x"}).status_code == 401


def test_chat_bagli_hasta_yok_403(istemci):
    r = chat(istemci, "Merhaba", user=AHMET_USER, rol="hasta")              # Ahmet hasta degil
    assert r.status_code == 403
    r = chat(istemci, "Merhaba", user="00000000-0000-4000-a000-0000000000ff", rol="refakatci")
    assert r.status_code == 403
    db.execute("UPDATE baglantilar SET refakatci_onayi=0 WHERE refakatci_id=?", (ZEYNEP_USER,))
    assert chat(istemci, "Merhaba", user=ZEYNEP_USER, rol="refakatci").status_code == 403


def test_chat_gecersiz_rol_422(istemci):
    r = istemci.post("/chat", headers=H(AYSE_USER), json={"rol": "doktor", "metin": "x"})
    assert r.status_code == 422


def test_chat_supabase_hatasi_502(istemci, monkeypatch):
    from myosa.common import supabase

    def patla(jwt):
        raise supabase.SupabaseHatasi("Auth'a ulaşılamadı")
    monkeypatch.setattr(supabase, "kullanici_id", patla)
    assert chat(istemci, "Merhaba").status_code == 502


# ---------------------------------------------------------------- /chat sozlesmesi
def test_chat_alan_semasi(istemci, fake_server):
    r = chat(istemci, "Merhaba")
    assert r.status_code == 200
    j = r.json()
    assert set(j) == {"konusma_id", "konusma_metni", "ekran_metni", "kaynaklar", "eylemler"}
    assert j["konusma_id"] and j["konusma_metni"] and j["ekran_metni"] == j["konusma_metni"]
    assert len(j["kaynaklar"]) == 1 and j["eylemler"] == []
    k = kayit(j["kaynaklar"][0])
    assert k["transkript"] == "Merhaba" and k["yapilandirilmis"]["konusma_id"] == j["konusma_id"]
    assert k["yapilandirilmis"]["cevap"] == j["konusma_metni"]
    j2 = chat(istemci, "Nasılsın", konusma_id=j["konusma_id"]).json()
    assert j2["konusma_id"] == j["konusma_id"]


def test_chat_acil_ifade_llme_gitmeden(istemci, monkeypatch):
    # LLM kasten ulasilamaz: acil yolu LLM'e gitmemeli
    monkeypatch.setattr(config, "LLM_BASE_URL", "http://127.0.0.1:1/v1")
    r = chat(istemci, "Düştüm!")
    j = r.json()
    assert r.status_code == 200 and j["eylemler"] == [{"tip": "acil_basladi"}]
    assert j["konusma_metni"] == "Buradayım. Yardım çağırdım, yakınların haberdar ediliyor. Olduğun yerde kal."
    olay = db.query("SELECT tetikleyici, adim, kanit FROM acil_olaylari WHERE hasta_id=?", (PID,))
    assert len(olay) == 1 and olay[0]["tetikleyici"] == "ai" and olay[0]["adim"] != "kapandi"
    assert json.loads(olay[0]["kanit"]) == {"metin": "Düştüm!", "kaynak": "sohbet"}
    assert len(j["kaynaklar"]) == 1
    chat(istemci, "Yine düştüm, yardım et")                   # acik olay varsa yenisi acilmaz
    assert len(db.query("SELECT id FROM acil_olaylari WHERE hasta_id=?", (PID,))) == 1


def test_chat_ahmeti_ara(istemci, fake_server):
    j = chat(istemci, "Ahmet'i ara").json()
    assert {"tip": "ara", "kisi_adi": "Ahmet", "telefon": "+905550000002"} in j["eylemler"]
    assert "Ahmet" in j["konusma_metni"]
    j = chat(istemci, "kızımla konuşmak istiyorum").json()
    assert j["eylemler"] == [{"tip": "ara", "kisi_adi": "Zeynep", "telefon": "+905550000003"}]
    j = chat(istemci, "birini arasam mı").json()                 # eslesme yok -> ilk refakatci
    assert j["eylemler"][0]["kisi_adi"] == "Ahmet"
    assert chat(istemci, "Ahmet beni aradı mı?").json()["eylemler"] == []


def test_chat_yer_beyani_ve_eylem(istemci, fake_server):
    j = chat(istemci, "Beşiktaş çarşısındayım").json()
    assert kayit(j["kaynaklar"][0])["yapilandirilmis"]["yer_beyani"] == "Beşiktaş Çarşı"
    j = chat(istemci, "Çaydanlığı ocağa koydum").json()
    y = kayit(j["kaynaklar"][0])["yapilandirilmis"]
    assert y["eylem"] == "çaydanlığı ocağa koydu" and "yer_beyani" not in y


def test_chat_tekrar_eden_soru(istemci, fake_server):
    a = chat(istemci, "Bugün hava nasıl?").json()
    b = chat(istemci, "Bugün hava nasıl?").json()
    c = chat(istemci, "Çay içtim").json()
    assert kayit(a["kaynaklar"][0])["yapilandirilmis"]["tekrar_eden_soru"] is False
    assert kayit(b["kaynaklar"][0])["yapilandirilmis"]["tekrar_eden_soru"] is True
    assert kayit(c["kaynaklar"][0])["yapilandirilmis"]["tekrar_eden_soru"] is False


def test_chat_refakatci_kayit_yazmaz(istemci, fake_server):
    r = chat(istemci, "Annem bugün nasıl?", user=AHMET_USER, rol="refakatci")
    j = r.json()
    assert r.status_code == 200 and j["kaynaklar"] == [] and j["eylemler"] == [] and j["konusma_metni"]
    assert db.query("SELECT id FROM kayitlar WHERE hasta_id=?", (PID,)) == []
    assert [m["speaker"] for m in db.query("SELECT speaker FROM messages WHERE patient_id=? ORDER BY ts, id", (PID,))] \
        == ["caregiver", "assistant"]


# ---------------------------------------------------------------- /events kimligi
def olay(c, tip, veri, secret=SECRET, zaman=ZAMAN, hasta=PID):
    h = {"X-Myosa-Secret": secret} if secret is not None else {}
    return c.post("/events", headers=h, json={"tip": tip, "hasta_id": hasta, "zaman": zaman, "veri": veri})


def test_events_secret_dogrulama(istemci, monkeypatch):
    monkeypatch.setenv("MYOSA_SHARED_SECRET", SECRET)
    assert olay(istemci, "veri_degisti", {"tablo": "takvim"}, secret=None).status_code == 401
    assert olay(istemci, "veri_degisti", {"tablo": "takvim"}, secret="yanlis").status_code == 401
    assert olay(istemci, "veri_degisti", {"tablo": "takvim"}).status_code == 202


def test_events_secret_ayarsiz_401_ama_dev_istisnasi(istemci, monkeypatch):
    monkeypatch.delenv("MYOSA_SHARED_SECRET", raising=False)
    monkeypatch.delenv("MYOSA_DEV_AUTH")
    assert olay(istemci, "veri_degisti", {"tablo": "takvim"}, secret="herhangi").status_code == 401
    assert olay(istemci, "veri_degisti", {"tablo": "takvim"}, secret=None).status_code == 401
    monkeypatch.setenv("MYOSA_DEV_AUTH", "1")                     # sqlite + dev auth: gecer
    assert olay(istemci, "veri_degisti", {"tablo": "takvim"}, secret=None).status_code == 202


@pytest.fixture
def evt(istemci, monkeypatch):
    monkeypatch.setenv("MYOSA_SHARED_SECRET", SECRET)
    return istemci


# ---------------------------------------------------------------- /events islemleri
def test_events_aksam_raporu(evt):
    r = olay(evt, "zamanlayici", {"is": "aksam_raporu"})
    assert r.status_code == 202
    rows = db.query("SELECT tur, icerik FROM raporlar WHERE hasta_id=?", (PID,))
    assert len(rows) == 1 and rows[0]["tur"] == "aksam"
    assert json.loads(rows[0]["icerik"])["tarih"] == "2026-12-05"
    olay(evt, "zamanlayici", {"is": "aksam_raporu"})                 # idempotent
    assert len(db.query("SELECT id FROM raporlar WHERE hasta_id=?", (PID,))) == 1


def test_events_hata_yutulur_202(evt):
    assert olay(evt, "zamanlayici", {"is": "yok_boyle_bir_is"}).status_code == 202
    assert olay(evt, "bilinmeyen", {}).status_code == 202
    assert olay(evt, "veri_degisti", {"tablo": "notlar", "kayit_id": "yok"}, hasta="baska-hasta").status_code == 202


def _mesaj(metin=None, ses=None, zaman="2026-12-05T16:00:00"):
    return db.insert("refakatci_mesajlari", {"hasta_id": PID, "yazan_id": AHMET_USER, "metin": metin, "ses_yolu": ses,
                                             "iletim_zamani": zaman})


def test_events_mesaj_teslimi(evt):
    m1 = _mesaj("Akşam yemeğe geliyorum")
    m2 = _mesaj(None, "ses/ahmet.m4a")
    gelecek = _mesaj("Yarın görüşürüz", zaman="2026-12-05T20:00:00")
    assert olay(evt, "veri_degisti", {"tablo": "refakatci_mesajlari", "kayit_id": m1}).status_code == 202
    ciktilar = {c["metin"]: c for c in db.query("SELECT * FROM hasta_ciktilari WHERE hasta_id=? AND tur='refakatci_mesaji'", (PID,))}
    assert set(ciktilar) == {"Ahmet sana bir mesaj bıraktı: Akşam yemeğe geliyorum", "Ahmet sana sesli bir mesaj bıraktı."}
    assert ciktilar["Ahmet sana sesli bir mesaj bıraktı."]["ses_yolu"] == "ses/ahmet.m4a"
    d = {r["id"]: r["durum"] for r in db.query("SELECT id, durum FROM refakatci_mesajlari")}
    assert d[m1] == d[m2] == "iletildi" and d[gelecek] == "bekliyor"        # zamani gelmeyen beklemeye devam
    olay(evt, "veri_degisti", {"tablo": "refakatci_mesajlari", "kayit_id": m1})
    assert len(db.query("SELECT id FROM hasta_ciktilari WHERE hasta_id=?", (PID,))) == 2   # tekrar teslim yok


def test_events_sinyal_tarama_mesaj_ve_gozetim(evt, monkeypatch):
    m = _mesaj("Geliyorum")
    cagri = []

    async def sahte_gozetim(pid, kural_sonucu=None):
        cagri.append((pid, kural_sonucu))
        return {"ozet": "x"}
    monkeypatch.setattr(olaylar.orchestrator, "run_surveillance", sahte_gozetim)
    assert olay(evt, "zamanlayici", {"is": "sinyal_tarama"}).status_code == 202       # 16:45: risk penceresi icinde
    assert db.one("SELECT durum FROM refakatci_mesajlari WHERE id=?", (m,))["durum"] == "iletildi"
    assert len(cagri) == 1 and cagri[0][0] == PID
    assert olay(evt, "zamanlayici", {"is": "sinyal_tarama"}, zaman="2026-12-05T11:00:00+03:00").status_code == 202
    assert len(cagri) == 1                                           # pencere disinda ve needs_agent yok: ajan calismaz


def test_events_beyan_konum_uyusmazligi(evt):
    with session.oturum(PID, "sistem"):
        kid = kaynak.kayit_yaz("Beşiktaş çarşısındayım", {"yer_beyani": "Beşiktaş Çarşı"})
    konum = db.insert("konumlar", {"hasta_id": PID, "zaman": "2026-12-05T16:40:00", "enlem": 41.0494, "boylam": 29.0127,
                                   "bilinen_yer": "Yıldız Parkı", "bolge_ici": 1})
    veri = {"sinyal": "beyan_konum_uyusmazligi", "kanit": {"konum_id": konum, "kayit_id": kid}}
    assert olay(evt, "kural_sinyali", veri).status_code == 202
    b = db.query("SELECT * FROM bildirimler WHERE hasta_id=?", (PID,))
    assert len(b) == 1 and b[0]["seviye"] == "sari" and b[0]["kaynak"] == "ai"
    assert b[0]["sinyal"] == "beyan_konum_uyusmazligi" and b[0]["baslik"] == "Söylenen yer ile konum farklı"
    assert "Beşiktaş Çarşı" in b[0]["metin"] and "Yıldız Parkı" in b[0]["metin"]
    assert json.loads(b[0]["kanit"]) == veri["kanit"]
    olay(evt, "kural_sinyali", veri)                                  # ayni kanit tekrar yazilmaz
    assert len(db.query("SELECT id FROM bildirimler WHERE hasta_id=?", (PID,))) == 1


def test_events_plansiz_cikis_yol_tarifi_bildirim_yok(evt):
    db.insert("konumlar", {"hasta_id": PID, "zaman": "2026-12-05T16:40:00", "enlem": 41.0494, "boylam": 29.0127,
                           "bilinen_yer": "Yıldız Parkı", "bolge_ici": 1})
    assert olay(evt, "kural_sinyali", {"sinyal": "plansiz_cikis", "kanit": {"konum_id": "k1"}}).status_code == 202
    c = db.query("SELECT tur, metin FROM hasta_ciktilari WHERE hasta_id=?", (PID,))
    assert len(c) == 1 and c[0]["tur"] == "yol_tarifi" and c[0]["metin"]
    assert db.query("SELECT id FROM bildirimler WHERE hasta_id=?", (PID,)) == []


def test_events_kacirilan_davet_sadece_log(evt):
    assert olay(evt, "kural_sinyali", {"sinyal": "kacirilan_davet", "kanit": {"cikti_id": "c1"}}).status_code == 202
    assert db.query("SELECT id FROM hasta_ciktilari WHERE hasta_id=?", (PID,)) == []
    assert db.query("SELECT id FROM bildirimler WHERE hasta_id=?", (PID,)) == []


def test_events_sohbet_daveti_sessiz_saatte_yok(evt, monkeypatch):
    monkeypatch.setattr(olaylar, "_iyi_saat_mi", lambda simdi: True)
    olay(evt, "zamanlayici", {"is": "sohbet_daveti_planla"}, zaman="2026-12-05T23:30:00+03:00")    # sessiz 22:00-07:00
    olay(evt, "zamanlayici", {"is": "sohbet_daveti_planla"}, zaman="2026-12-05T06:30:00+03:00")
    assert db.query("SELECT id FROM hasta_ciktilari WHERE hasta_id=?", (PID,)) == []


def test_events_sohbet_daveti_yazilir_ve_iki_saat_siniri(evt, monkeypatch):
    monkeypatch.setattr(olaylar, "_iyi_saat_mi", lambda simdi: True)
    olay(evt, "zamanlayici", {"is": "sohbet_daveti_planla"}, zaman="2026-12-05T15:00:00+03:00")
    c = db.query("SELECT tur, metin FROM hasta_ciktilari WHERE hasta_id=?", (PID,))
    assert len(c) == 1 and c[0]["tur"] == "sohbet_daveti"
    assert "Ayşe" in c[0]["metin"] and any(k in c[0]["metin"] for k in ("Zeki Müren", "dikiş makinesi", "Deniz"))
    olay(evt, "zamanlayici", {"is": "sohbet_daveti_planla"}, zaman="2026-12-05T16:00:00+03:00")    # <2 saat
    assert len(db.query("SELECT id FROM hasta_ciktilari WHERE hasta_id=?", (PID,))) == 1
    olay(evt, "zamanlayici", {"is": "sohbet_daveti_planla"}, zaman="2026-12-05T17:30:00+03:00")    # >2 saat
    assert len(db.query("SELECT id FROM hasta_ciktilari WHERE hasta_id=?", (PID,))) == 2


def test_events_sohbet_daveti_iyi_saat_degilse_yok(evt, monkeypatch):
    monkeypatch.setattr(olaylar, "_iyi_saat_mi", lambda simdi: False)
    olay(evt, "zamanlayici", {"is": "sohbet_daveti_planla"}, zaman="2026-12-05T15:00:00+03:00")
    assert db.query("SELECT id FROM hasta_ciktilari WHERE hasta_id=?", (PID,)) == []


def test_events_not_hafizaya_onayli_ani(evt):
    nid = db.insert("notlar", {"hasta_id": PID, "yazan_id": AHMET_USER, "metin": "Annem sabahları sade kahve içer",
                               "zaman": "2026-12-05T16:40:00"})
    veri = {"tablo": "notlar", "kayit_id": nid}
    assert olay(evt, "veri_degisti", veri).status_code == 202
    m = db.query("SELECT * FROM memories WHERE patient_id=?", (PID,))
    assert len(m) == 1 and m[0]["status"] == "approved" and m[0]["source"] == "refakatci"
    assert m[0]["content"] == "Annem sabahları sade kahve içer" and m[0]["embedding"]
    olay(evt, "veri_degisti", veri)
    assert len(db.query("SELECT id FROM memories WHERE patient_id=?", (PID,))) == 1       # tekrar eklenmez


def test_events_diger_veri_degisti_audit(evt):
    olay(evt, "veri_degisti", {"tablo": "takvim", "kayit_id": "t1"})
    a = db.query("SELECT tool, details FROM audit_log WHERE patient_id=?", (PID,))
    assert len(a) == 1 and a[0]["tool"] == "veri_degisti" and "takvim" in a[0]["details"]


# ---------------------------------------------------------------- eski uclar, saglik
@pytest.mark.parametrize("yol", ["/chat/patient", "/chat/caregiver", "/events/sensor", "/surveillance/run",
                                 "/reports/daily", "/review-queue/x"])
def test_eski_uclar_varsayilan_kapali(istemci, yol):
    assert istemci.post(yol, json={"patient_id": PID, "text": "x"}).status_code in (404, 405)
    assert istemci.get("/notifications", params={"patient_id": PID}).status_code == 404
    assert istemci.get("/review-queue", params={"patient_id": PID}).status_code == 404


def test_eski_uclar_dev_bayragiyla_acilir(monkeypatch, fake_server):
    monkeypatch.setenv("MYOSA_DEV_ENDPOINTS", "1")
    c = TestClient(app_mod.uygulama_olustur())
    assert c.get("/notifications", params={"patient_id": PID}).status_code == 200
    assert c.get("/notifications", params={"patient_id": "yok"}).status_code == 404
    r = c.post("/chat/patient", json={"patient_id": PID, "text": "Merhaba"})
    assert r.status_code == 200 and r.json()["cevap"] == r.json()["konusma_metni"]


def test_health_ve_kok(istemci):
    j = istemci.get("/health").json()
    assert j["ok"] is True and j["arac_modu"] == "ici" and isinstance(j["sunucular"], list)
    assert istemci.get("/", follow_redirects=False).status_code in (302, 307)


def test_scheduler_supabase_de_kapali(monkeypatch):
    from myosa.service import scheduler
    monkeypatch.setenv("REFAKAT_SCHEDULER", "1")
    assert scheduler.enabled() is True
    monkeypatch.setenv("MYOSA_DB_BACKEND", "supabase")
    assert scheduler.enabled() is False
