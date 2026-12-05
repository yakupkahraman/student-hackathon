import json

import pytest

from myosa.common import db
from myosa.mcp_servers.rapor import server as rs
from tests.helpers import call, stdio_server

P = "p-ayse"
D = "2026-12-05"


def _fixture():
    m1 = db.insert("medications", {"patient_id": P, "name": "Donepezil", "dose": "5 mg", "times": json.dumps(["09:00", "13:00"]),
                                   "window_minutes": 120, "active": 1})
    db.insert("medications", {"patient_id": P, "name": "Vitamin D", "dose": "1", "times": json.dumps(["21:00"]),
                              "window_minutes": 120, "active": 1})
    db.insert("medication_logs", {"patient_id": P, "medication_id": m1, "scheduled_time": "09:00", "date": D,
                                  "taken_at": D + "T09:05:00", "source": "patient"})
    # 13:00 dozu kacirildi, 21:00 henuz gelmedi
    for ts, o, t in [("08:30", "remembered", "kahvaltı"), ("10:00", "forgot", "Elif'in ziyareti"),
                     ("11:00", "forgot", "anahtar"), ("12:00", "repeated_question", "Saat kaç"),
                     ("12:30", "repeated_question", "Saat kaç"), ("15:00", "remembered", "ilaç")]:
        db.insert("recall_events", {"patient_id": P, "ts": f"{D}T{ts}:00", "topic": t, "outcome": o})
    for ts in ("16:10", "16:30"):
        db.insert("observations", {"patient_id": P, "ts": f"{D}T{ts}:00", "kind": "agitation", "severity": 2,
                                   "note": "huzursuz", "source": "family"})
    for ts, hr, st in [("09:00", 70, 100), ("12:00", 80, 300), ("16:30", 95, 50)]:
        db.insert("vitals", {"patient_id": P, "ts": f"{D}T{ts}:00", "heart_rate": hr, "steps": st})
    db.insert("sleep_sessions", {"patient_id": P, "date": D, "minutes": 360, "awakenings": 3})
    db.insert("locations", {"patient_id": P, "ts": D + "T14:00:00", "lat": 41.0505, "lon": 28.9938, "label": "evde"})
    db.insert("locations", {"patient_id": P, "ts": D + "T14:30:00", "lat": 41.0605, "lon": 28.9938, "label": "dışarıda"})
    db.insert("locations", {"patient_id": P, "ts": D + "T15:00:00", "lat": 41.0505, "lon": 28.9938, "label": "evde"})
    db.insert("memories", {"patient_id": P, "kind": "event", "content": "Elif geldi", "status": "pending", "source": "patient",
                           "created_at": D + "T12:00:00"})
    db.insert("memories", {"patient_id": P, "kind": "fact", "content": "x", "status": "conflict", "source": "patient",
                           "created_at": D + "T12:00:00"})


def test_daily_report_sections():
    _fixture()
    r = rs.create_daily_family_report()
    assert r["ok"]
    x = r["rapor"]
    for k in ("ozet", "hafiza", "ruh_hali", "ilaclar", "saglik", "konum", "onay_bekleyen", "degisiklikler", "yarin_icin"):
        assert k in x
    assert x["hasta"] == "A.T." and "Ayşe" not in json.dumps(x, ensure_ascii=False)
    assert {u["konu"] for u in x["hafiza"]["unutulanlar"]} == {"Elif'in ziyareti", "anahtar"}
    assert x["hafiza"]["tekrar_eden_sorular"] == [{"konu": "Saat kaç", "sayi": 2}]
    assert x["hafiza"]["hatirlama_orani"] == 0.5
    assert x["ruh_hali"]["huzursuzluk_sayisi"] == 2 and x["ruh_hali"]["aksam_huzursuzlugu"]
    assert x["ilaclar"]["alinan"] == 1 and x["ilaclar"]["kacirilan"] == 1
    durum = {(d["ilac"], d["saat"]): d["durum"] for d in x["ilaclar"]["dozlar"]}
    assert durum[("Donepezil", "13:00")] == "alınmadı" and durum[("Vitamin D", "21:00")] == "henüz zamanı gelmedi"
    assert x["saglik"]["nabiz"] == {"min": 70, "ort": 81.7, "maks": 95}
    assert x["saglik"]["uyku"]["saat"] == 6.0 and x["saglik"]["adim"] == 450
    assert x["konum"]["cikis_sayisi"] == 1 and [o["tur"] for o in x["konum"]["olaylar"]] == ["cikis", "donus"]
    assert (x["onay_bekleyen"]["bekleyen"], x["onay_bekleyen"]["celisen"], x["onay_bekleyen"]["toplam"]) == (1, 1, 2)
    assert 1 <= len(x["yarin_icin"]) <= 3 and x["ozet"]


def test_report_saved_and_audited():
    _fixture()
    r = rs.create_daily_family_report()
    row = db.one("SELECT * FROM reports WHERE id=?", (r["report_id"],))
    assert row["kind"] == "daily_family" and row["period_start"] == D
    assert db.one("SELECT * FROM audit_log WHERE tool='create_daily_family_report'")
    g = rs.get_report(r["report_id"])
    assert g["ok"] and g["rapor"]["tarih"] == D
    assert rs.get_report("yok")["error"] == "not_found"


def test_empty_db_robust():
    for fn in (rs.create_daily_family_report, rs.create_weekly_report, rs.create_doctor_summary):
        r = fn()
        assert r["ok"], r
    x = rs.create_daily_family_report()["rapor"]
    assert x["saglik"]["nabiz"] == "veri yok" and x["ilaclar"]["ozet"] == "veri yok"
    assert x["konum"]["ozet"] == "veri yok" and x["hafiza"]["karsilastirma"] == "veri yok"
    assert x["yarin_icin"]


def test_weekly_and_doctor():
    _fixture()
    w = rs.create_weekly_report()["rapor"]
    assert len(w["gunler"]) == 7 and w["ilac"]["kacirilan"] == 1 and w["egilimler"]
    d = rs.create_doctor_summary(days=14)["rapor"]
    assert d["siklik"]["tekrar_eden_soru"] == 2 and d["siklik"]["huzursuzluk"] == 2
    assert d["ilac_uyumu"] == {"alinan": 1, "kacirilan": 1, "uyum_yuzdesi": 50}
    assert d["aile_notlari"] and "teşhis" in d["uyari"]
    assert db.query("SELECT kind FROM reports ORDER BY kind") == [{"kind": "doctor"}, {"kind": "weekly"}]


def test_role_forbidden(as_role):
    as_role("hasta")
    r = rs.create_daily_family_report()
    assert r["ok"] is False and r["error"] == "forbidden"


def test_seed_demo(tmp_path, monkeypatch):
    seed_mod = pytest.importorskip("myosa.data.seed")
    path = str(tmp_path / "demo.db")
    monkeypatch.setenv("REFAKAT_DB_PATH", path)
    db.reset_connection()
    seed_mod.seed(db_path=path)
    db.reset_connection()
    monkeypatch.setenv("REFAKAT_NOW", "2026-12-05T20:30:00")
    r = rs.create_daily_family_report("2026-12-05")
    assert r["ok"] and r["rapor"]["ozet"]
    assert rs.create_doctor_summary()["ok"] and rs.create_weekly_report()["ok"]
    print("OZET:", r["rapor"]["ozet"])
    db.reset_connection()


async def test_stdio():
    _fixture()
    async with stdio_server("rapor", role="rapor") as s:
        names = {t.name for t in await s.list_tools()}
        assert {"create_daily_family_report", "create_weekly_report", "create_doctor_summary", "get_report"} <= names
        r = await call(s, "create_daily_family_report", {})
        assert r["ok"] and r["rapor"]["ilaclar"]["kacirilan"] == 1
        g = await call(s, "get_report", {"report_id": r["report_id"]})
        assert g["ok"]
