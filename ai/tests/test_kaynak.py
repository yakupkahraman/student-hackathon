"""kaynak.py: SQLite arka ucunda tum ortak veri erisim fonksiyonlari."""
import json

import pytest

from myosa.common import db, kaynak, session, supabase
from myosa.data.ortak_demo import AHMET_USER, AKSAM_ILAC_ID, AYSE_USER, SABAH_ILAC_ID, ZEYNEP_USER
from tests.conftest import PATIENT_ID


def test_hasta_ve_profil():
    h = kaynak.hasta()
    assert h["profil"]["meslek"] == "emekli terzi" and h["sessiz_saat_bas"] == "22:00"
    assert kaynak.ad() == "Ayşe" and kaynak.takma_ad() == "A. Hanım"
    assert [a["ad"] for a in kaynak.aile()] == ["Ahmet", "Zeynep", "Deniz"]
    assert kaynak.vefat_edenler()[0]["ad"] == "Mehmet" and "sorulursa" in kaynak.vefat_edenler()[0]
    assert len(kaynak.rutin()) == 4 and len(kaynak.sakinlestirenler()) == 3 and len(kaynak.tetikleyiciler()) == 3


def test_hasta_bul_iki_rol():
    assert kaynak.hasta_bul(AYSE_USER, "hasta") == PATIENT_ID
    assert kaynak.hasta_bul(AHMET_USER, "refakatci") == PATIENT_ID
    assert kaynak.hasta_bul(AHMET_USER, "hasta") is None
    assert kaynak.hasta_bul("bilinmeyen", "refakatci") is None
    # onaylanmamis baglanti sayilmaz
    db.execute("UPDATE baglantilar SET refakatci_onayi=0 WHERE refakatci_id=?", (ZEYNEP_USER,))
    assert kaynak.hasta_bul(ZEYNEP_USER, "refakatci") is None


def test_refakatciler():
    r = kaynak.refakatciler()
    assert [(x["ad"], x["telefon"], x["sira"], x["user_id"]) for x in r] == [
        ("Ahmet Yılmaz", "+905550000002", 1, AHMET_USER), ("Zeynep Yılmaz", "+905550000003", 2, ZEYNEP_USER)]


def test_ilac_durumu_ve_cift_doz():
    d = kaynak.ilac_durumu()
    assert [(x["saat"], x["etiket"], x["alindi"], x["zaman"]) for x in d] == [
        ("09:00", "sabah ilacı", False, None), ("21:00", "akşam ilacı", False, None)]
    r = kaynak.ilac_alindi(SABAH_ILAC_ID, "hasta_buton")
    assert r == {"durum": "kaydedildi", "zaman": "2026-12-05T16:45:00"}
    r2 = kaynak.ilac_alindi(SABAH_ILAC_ID)
    assert r2 == {"durum": "zaten_alindi", "zaman": "2026-12-05T16:45:00"}
    assert db.one("SELECT COUNT(*) AS n FROM ilac_kayitlari")["n"] == 1
    d = kaynak.ilac_durumu()
    assert d[0]["alindi"] and d[0]["zaman"] == "16:45" and not d[1]["alindi"]
    assert kaynak.ilac_durumu("2026-12-04")[0]["alindi"] is False
    assert kaynak.ilac_alindi("yok")["durum"] == "bulunamadi"
    with pytest.raises(ValueError):
        kaynak.ilac_alindi(AKSAM_ILAC_ID, "baska")


def test_acil_baslat():
    a = kaynak.acil_baslat({"neden": "kayip"})
    assert a["yeni"] is True
    b = kaynak.acil_baslat({"neden": "tekrar"})
    assert b == {"olay_id": a["olay_id"], "yeni": False}
    row = db.one("SELECT tetikleyici, adim, kanit FROM acil_olaylari WHERE id=?", (a["olay_id"],))
    assert row["tetikleyici"] == "ai" and json.loads(row["kanit"]) == {"neden": "kayip"}
    db.execute("UPDATE acil_olaylari SET adim='kapandi'")
    assert kaynak.acil_baslat({})["yeni"] is True


def test_konum_bolge_ev_takvim():
    assert kaynak.son_konum() is None
    db.insert("konumlar", {"hasta_id": PATIENT_ID, "zaman": "2026-12-05T16:00:00", "enlem": 41.05, "boylam": 29.0, "bolge_ici": 1})
    db.insert("konumlar", {"hasta_id": PATIENT_ID, "zaman": "2026-12-05T16:30:00+03:00", "enlem": 41.06, "boylam": 29.01, "bolge_ici": 0})
    db.insert("konumlar", {"hasta_id": PATIENT_ID, "zaman": "2026-12-04T10:00:00", "enlem": 41.0, "boylam": 29.0})
    s = kaynak.son_konum()
    assert s["enlem"] == 41.06 and s["bolge_ici"] is False and s["zaman"] == "2026-12-05T16:30:00"
    assert len(kaynak.konumlar()) == 2 and len(kaynak.konumlar("2026-12-04")) == 1
    assert {b["ad"] for b in kaynak.guvenli_bolgeler()} == {"Ev", "Beşiktaş Çarşı", "Yıldız Parkı"}
    ev = kaynak.ev()
    assert (ev["enlem"], ev["boylam"], ev["yaricap_m"]) == (41.0478, 29.0083, 150) and "Beşiktaş" in ev["adres"]
    db.execute("DELETE FROM guvenli_bolgeler WHERE ad='Ev'")
    assert kaynak.ev()["yaricap_m"] == 300
    db.insert("takvim", {"hasta_id": PATIENT_ID, "baslik": "Çarşı", "baslangic": "2026-12-05T11:00:00Z", "silindi": 0})
    db.insert("takvim", {"hasta_id": PATIENT_ID, "baslik": "Silinmis", "baslangic": "2026-12-05T12:00:00", "silindi": 1})
    db.insert("takvim", {"hasta_id": PATIENT_ID, "baslik": "Yarin", "baslangic": "2026-12-06T12:00:00", "silindi": 0})
    t = kaynak.bugunku_takvim()
    assert [x["baslik"] for x in t] == ["Çarşı"]


def test_yerel():
    assert kaynak.yerel("2026-12-05T13:45:00+00:00") == "2026-12-05T16:45:00"
    assert kaynak.yerel("2026-12-05T13:45:00Z") == "2026-12-05T16:45:00"
    assert kaynak.yerel("2026-12-05T16:45:00+03:00") == "2026-12-05T16:45:00"
    assert kaynak.yerel("2026-12-05T16:45:00") == "2026-12-05T16:45:00"
    assert kaynak.yerel("09:00:00") == "09:00:00" and kaynak.yerel(None) is None


def test_bildirim_yaz():
    with pytest.raises(ValueError):
        kaynak.bildirim_yaz("kirmizi", "x", "b", "m")
    r = kaynak.bildirim_yaz("turuncu", "tekrar_soru", "Başlık", "Metin", {"konusma": "c1", "n": 3})
    assert r["yazildi"] and r["id"]
    # ayni sinyal + kanit alt kumesi: tekrar yazilmaz
    assert kaynak.bildirim_yaz("sari", "tekrar_soru", "b", "m", {"n": 3})["yazildi"] is False
    assert kaynak.bildirim_yaz("sari", "tekrar_soru", "b", "m")["yazildi"] is False
    # farkli kanit ya da sinyal: yazilir
    assert kaynak.bildirim_yaz("sari", "tekrar_soru", "b", "m", {"n": 4})["yazildi"] is True
    assert kaynak.bildirim_yaz("sari", "baska", "b", "m", {"n": 3})["yazildi"] is True
    row = db.one("SELECT kaynak, seviye, durum, olusturuldu FROM bildirimler WHERE id=?", (r["id"],))
    assert row == {"kaynak": "ai", "seviye": "turuncu", "durum": "yeni", "olusturuldu": "2026-12-05T16:45:00"}
    assert kaynak.bildirim_sayilari("2026-12-05") == {"sari": 2, "turuncu": 1, "kirmizi": 0}
    assert kaynak.bildirim_sayilari("2026-12-04") == {"sari": 0, "turuncu": 0, "kirmizi": 0}


def test_cikti_kayit_mesaj():
    with pytest.raises(ValueError):
        kaynak.cikti_yaz("bilinmeyen", "x")
    cid = kaynak.cikti_yaz("sakinlestirme", "Buradayım.")
    assert db.one("SELECT tur, metin FROM hasta_ciktilari WHERE id=?", (cid,)) == {"tur": "sakinlestirme", "metin": "Buradayım."}
    kaynak.kayit_yaz("Çay koydum", {"duygu": "sakin"})
    k = kaynak.bugunku_kayitlar()
    assert len(k) == 1 and k[0]["yapilandirilmis"] == {"duygu": "sakin"} and k[0]["zaman"] == "2026-12-05T16:45:00"
    m1 = db.insert("refakatci_mesajlari", {"hasta_id": PATIENT_ID, "metin": "Selam", "iletim_zamani": "2026-12-05T16:00:00", "durum": "bekliyor"})
    db.insert("refakatci_mesajlari", {"hasta_id": PATIENT_ID, "metin": "Sonra", "iletim_zamani": "2026-12-05T18:00:00", "durum": "bekliyor"})
    b = kaynak.bekleyen_mesajlar(session.now())
    assert [x["id"] for x in b] == [m1]
    assert kaynak.mesaj_iletildi(m1, "2026-12-05T16:45:00") is True
    assert kaynak.bekleyen_mesajlar("2026-12-05T16:45:00") == []


def test_rapor():
    assert kaynak.rapor_var("aksam", "2026-12-05") is False
    rid = kaynak.rapor_yaz("aksam", "2026-12-05T00:00:00", "2026-12-06T00:00:00", {"ozet": "x"})
    assert kaynak.rapor_var("aksam", "2026-12-05") is True and kaynak.rapor_var("aksam", "2026-12-04") is False
    assert json.loads(db.one("SELECT icerik FROM raporlar WHERE id=?", (rid,))["icerik"]) == {"ozet": "x"}
    kaynak.gunluk_ozet_yaz("2026-12-05", "bir")
    kaynak.gunluk_ozet_yaz("2026-12-05", "iki")
    assert db.query("SELECT ozet FROM gunluk_ozetler") == [{"ozet": "iki"}]


def test_oturum_baglami():
    with session.oturum("baska-hasta", "hasta", conversation_id="c9", now="2026-12-05T10:00:00+00:00", user_jwt="J"):
        assert session.current().patient_id == "baska-hasta" and session.current().conversation_id == "c9"
        assert session.now_iso() == "2026-12-05T13:00:00" and session.today() == "2026-12-05"
        assert session.user_jwt() == "J"
    assert session.current().patient_id == PATIENT_ID and session.user_jwt() is None
    assert session.now_iso() == "2026-12-05T16:45:00"


def test_dev_auth(monkeypatch):
    assert supabase.kullanici_id("dev:u1") is None          # MYOSA_DEV_AUTH kapali
    monkeypatch.setenv("MYOSA_DEV_AUTH", "1")
    assert supabase.kullanici_id("dev:u1") == "u1"
    assert supabase.kullanici_id("") is None
