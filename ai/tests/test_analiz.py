import asyncio
from datetime import datetime, timedelta

from myosa.common import db
from myosa.mcp_servers.analiz import metrics, server as srv
from tests.conftest import PATIENT_ID
from tests.helpers import call, stdio_server

PID = PATIENT_ID
NOW = datetime.fromisoformat("2026-12-05T16:45:00")


def seed(days=21, today_repeats=0, today_hr=None):
    for i in range(1, days + 1):
        d = (NOW.date() - timedelta(days=i)).isoformat()
        for h in (17, 18, 19, 20):
            if (i + h) % 2 == 0 or h in (18, 19):
                db.insert("observations", {"patient_id": PID, "ts": f"{d}T{h}:15:00", "kind": "agitation", "severity": 2})
        if i % 2 == 0:
            db.insert("observations", {"patient_id": PID, "ts": f"{d}T11:00:00", "kind": "repeat_question"})
        for k in range(6):
            db.insert("vitals", {"patient_id": PID, "ts": f"{d}T{8 + k}:00:00", "heart_rate": 68 + (i + k) % 5, "steps": 300})
        db.insert("sleep_sessions", {"patient_id": PID, "date": d, "minutes": 420 + (i % 3) * 10, "awakenings": 1})
        for k, o in enumerate(["remembered"] * 3 + ["forgot"]):
            db.insert("recall_events", {"patient_id": PID, "ts": f"{d}T10:{k}0:00", "topic": "x", "outcome": o})
    t = NOW.date().isoformat()
    for k in range(today_repeats):
        db.insert("observations", {"patient_id": PID, "ts": f"{t}T1{k % 6}:00:00", "kind": "repeat_question"})
    if today_hr:
        for m in (-50, -40, -30, -20, -10):
            ts = (NOW + timedelta(minutes=m)).isoformat(timespec="seconds")
            db.insert("vitals", {"patient_id": PID, "ts": ts, "heart_rate": today_hr, "steps": 10})


def test_genel_varsayim_3_gun():
    seed(days=3)
    w = srv.get_risk_window()
    assert w["kaynak"] == "genel_varsayim"
    assert (w["baslangic"], w["bitis"]) == ("16:00", "20:00")
    assert w["guven"] < 0.5
    assert srv.get_baseline()["kaynak"] == "genel_varsayim"
    assert srv.detect_changes()["degisiklikler"] == []


def test_kisisel_pencere_21_gun():
    seed(days=21)
    w = srv.get_risk_window()
    assert w["kaynak"] == "kisisel_veri"
    assert (w["baslangic"], w["bitis"]) == ("17:00", "21:00")
    assert w["guven"] == 0.9
    p = srv.get_hourly_pattern()
    assert p["saatler"][18]["sayi"] == 21 and len(p["saatler"]) == 24


def test_gun_batimi_penceresi_hasta_kaydindan_gelir():
    seed(days=3)
    db.execute("UPDATE hastalar SET gun_batimi_bas='15:00', gun_batimi_bit='19:00' WHERE id=?", (PID,))
    w = srv.get_risk_window()
    assert w["kaynak"] == "genel_varsayim" and (w["baslangic"], w["bitis"]) == ("15:00", "19:00")


def test_current_risk_son_nabiz_vitals_tablosundan():
    seed(days=21, today_hr=101)
    r = srv.get_current_risk()
    assert r["son_nabiz"]["deger"] == 101 and r["son_nabiz"]["zaman"].startswith("2026-12-05T16:35")
    assert srv.get_current_risk()["risk_penceresi"]["kaynak"] == "kisisel_veri"


def test_baseline_ve_gelisim():
    seed(days=21)
    b = srv.get_baseline()
    assert b["kaynak"] == "kisisel_veri" and b["veri_gunu"] == 21
    assert 68 <= b["ortalamalar"]["nabiz"] <= 72
    assert b["ortalamalar"]["tekrar_soru"] > 0


def test_detect_changes_tekrar_soru():
    seed(days=21, today_repeats=8)
    ch = srv.detect_changes()["degisiklikler"]
    alanlar = {c["alan"]: c for c in ch}
    assert "tekrar_soru" in alanlar and alanlar["tekrar_soru"]["z"] >= 1.5
    assert "soru" in alanlar["tekrar_soru"]["yorum"]


def test_detect_changes_normal_gun():
    seed(days=21)
    assert srv.detect_changes()["degisiklikler"] == []


def test_good_window_ve_cognition():
    seed(days=21)
    g = srv.get_good_window()
    assert g["kaynak"] == "kisisel_veri" and len(g["saatler"]) == 3
    # aksam saatleri (huzursuzluk) en iyi olmamali
    assert not any(s["saat"] in ("18:00", "19:00") for s in g["saatler"])
    c = srv.get_daily_cognition("2026-12-04")
    assert c["hatirlama_orani"] == 0.75 and "yorum" in c


def test_current_risk_pencerede_ve_sapma():
    seed(days=21, today_repeats=8, today_hr=100)
    r = srv.get_current_risk()
    assert 0 < r["risk"] <= 1
    assert r["risk"] >= 0.5
    assert any("nabız" in g for g in r["gerekceler"])
    assert any("soru" in g for g in r["gerekceler"])


def test_current_risk_sakin():
    seed(days=21)
    r = metrics.current_risk(PID, datetime.fromisoformat("2026-12-05T09:00:00"))
    assert r["risk"] < 0.2


def test_rol_gozetim_izinli_hasta_yasak(as_role):
    as_role("hasta")
    assert srv.get_current_risk()["error"] == "forbidden"


def test_stdio():
    seed(days=21)

    async def go():
        async with stdio_server("analiz", role="gozetim") as s:
            tools = {t.name for t in await s.list_tools()}
            assert {"get_risk_window", "detect_changes", "get_current_risk"} <= tools
            r = await call(s, "get_risk_window", {})
            assert r["ok"] and r["baslangic"] == "17:00"
    asyncio.run(go())
