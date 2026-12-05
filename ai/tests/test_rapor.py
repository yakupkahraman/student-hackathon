import json

from myosa.common import db, kaynak
from myosa.data.ortak_demo import SABAH_ILAC_ID
from myosa.mcp_servers.rapor import builder
from myosa.mcp_servers.rapor import server as rs
from tests.conftest import PATIENT_ID as P
from tests.helpers import call, stdio_server

D = "2026-12-05"
YASAK = ("teşhis", "tarama", "tedavi", "donepezil", " mg")
LAT, LON = 41.0478, 29.0083


def _fixture():
    kaynak.ilac_alindi(SABAH_ILAC_ID)           # 16:45 simdi; 21:00 henuz gelmedi
    for ts, o, t in [("08:30", "remembered", "kahvaltı"), ("10:00", "forgot", "Zeynep'in ziyareti"),
                     ("11:00", "forgot", "anahtar"), ("12:00", "repeated_question", "Saat kaç"),
                     ("12:30", "repeated_question", "Saat kaç"), ("15:00", "remembered", "ilaç")]:
        db.insert("recall_events", {"patient_id": P, "ts": f"{D}T{ts}:00", "topic": t, "outcome": o})
    db.insert("observations", {"patient_id": P, "ts": f"{D}T16:10:00", "kind": "agitation", "severity": 2,
                               "note": "huzursuz", "source": "family"})
    kaynak.kayit_yaz("yine sordum", {"tekrar_eden_soru": True})
    kaynak.kayit_yaz("merhaba", {})
    for ts, dlat, dlon in [("14:00:00", 0, 0), ("14:30:00", 0.01, -0.01), ("15:00:00", 0.0002, 0)]:
        db.insert("konumlar", {"hasta_id": P, "zaman": f"{D}T{ts}", "enlem": LAT + dlat, "boylam": LON + dlon})
    db.insert("memories", {"patient_id": P, "kind": "event", "content": "Zeynep geldi", "status": "pending",
                           "source": "patient", "created_at": f"{D}T12:00:00"})
    db.insert("bildirimler", {"hasta_id": P, "seviye": "sari", "kaynak": "ai", "sinyal": "x", "baslik": "b",
                              "metin": "m", "olusturuldu": f"{D}T13:00:00"})


def test_aksam_raporu_alanlari():
    _fixture()
    r = rs.create_daily_family_report()
    assert r["ok"] and r["yeni"] is True
    x = r["rapor"]
    assert x["tarih"] == D and x["kaynak"] == "ai"
    assert x["ozet"].startswith("Ayşe bugün 2 konuyu unuttu, 3 soruyu tekrar sordu.")
    assert "Onayınızı bekleyen 1 anı var." in x["ozet"] and "Akşamüstü kısa bir huzursuzluk oldu." in x["ozet"]
    assert 1 <= len(x["oneriler"]) <= 3
    assert x["oneriler"][-1] == "Bu bir gözlem özetidir; değişiklik fark ederseniz doktorunuza danışın."
    assert x["uyarilar"] == {"sari": 1, "turuncu": 0, "kirmizi": 0}
    assert {u["konu"] for u in x["unutulanlar"]} == {"Zeynep'in ziyareti", "anahtar"}
    assert x["tekrar_eden_sorular"] == [{"konu": "Saat kaç", "sayi": 2}] and x["tekrar_eden_soru"] == 3
    assert x["konusma_sayisi"] == 2 and x["bekleyen_anilar"] == 1
    assert [(i["etiket"], i["durum"]) for i in x["ilaclar"]] == [("sabah ilacı", "alındı"), ("akşam ilacı", "henüz zamanı gelmedi")]
    assert x["konum"]["cikis_sayisi"] == 1 and x["konum"]["bolge_disi"] == 1 and x["konum"]["en_uzak_m"] > 1000


def test_aksam_raporu_idempotent_ve_kayitli():
    _fixture()
    a = builder.aksam_raporu_yaz()
    b = builder.aksam_raporu_yaz(D)
    assert a["yeni"] is True and b["yeni"] is False and a["rapor_id"] == b["rapor_id"]
    assert b["icerik"]["ozet"] == a["icerik"]["ozet"]
    assert db.one("SELECT COUNT(*) AS n FROM raporlar WHERE tur='aksam'")["n"] == 1
    assert db.one("SELECT ozet FROM gunluk_ozetler WHERE tarih=?", (D,))["ozet"] == a["icerik"]["ozet"]
    g = rs.get_report(a["rapor_id"])
    assert g["ok"] and g["rapor"]["tarih"] == D and g["tur"] == "aksam"
    assert rs.get_report("yok")["error"] == "not_found"


def test_tool_audit_ve_ikinci_cagri():
    r1 = rs.create_daily_family_report()
    r2 = rs.create_daily_family_report()
    assert r1["yeni"] and not r2["yeni"] and r1["report_id"] == r2["report_id"]
    assert db.one("SELECT * FROM audit_log WHERE tool='create_daily_family_report'")
    assert rs.create_daily_family_report("bozuk")["error"] == "invalid"


def test_bos_veri_saglam():
    x = rs.create_daily_family_report()["rapor"]
    assert x["tarih"] == D and x["ozet"] and x["uyarilar"] == {"sari": 0, "turuncu": 0, "kirmizi": 0}
    assert x["konum"]["veri"] is False and x["unutulanlar"] == []
    assert x["oneriler"][-1].startswith("Bu bir gözlem özetidir")
    assert rs.create_weekly_report()["ok"] and rs.create_doctor_summary()["ok"]


def test_haftalik_yazilmaz_doktor_haftalik_doktor_olarak_yazilir():
    _fixture()
    w = rs.create_weekly_report()
    assert w["ok"] and w["report_id"] is None and len(w["rapor"]["gunler"]) == 7 and w["rapor"]["egilimler"]
    assert db.query("SELECT * FROM raporlar") == []
    d = rs.create_doctor_summary(days=14)
    assert d["ok"]
    x = d["rapor"]
    assert x["siklik"]["tekrar_eden_soru"] == 2 and x["siklik"]["huzursuzluk"] == 1
    assert x["uyari"] and x["tarih"] == D
    assert db.query("SELECT tur FROM raporlar") == [{"tur": "haftalik_doktor"}]
    assert rs.get_report(d["report_id"])["tur"] == "haftalik_doktor"


def test_cikti_teshis_dili_ve_ilac_adi_yok():
    _fixture()
    s = json.dumps([rs.create_daily_family_report(), rs.create_weekly_report(), rs.create_doctor_summary()],
                   ensure_ascii=False).lower()
    for y in YASAK:
        assert y not in s


def test_role_forbidden(as_role):
    as_role("hasta")
    r = rs.create_daily_family_report()
    assert r["ok"] is False and r["error"] == "forbidden"


async def test_stdio():
    _fixture()
    async with stdio_server("rapor", role="rapor") as s:
        names = {t.name for t in await s.list_tools()}
        assert {"create_daily_family_report", "create_weekly_report", "create_doctor_summary", "get_report"} <= names
        r = await call(s, "create_daily_family_report", {})
        assert r["ok"] and r["rapor"]["tarih"] == D
        g = await call(s, "get_report", {"report_id": r["report_id"]})
        assert g["ok"]
