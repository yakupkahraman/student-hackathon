from myosa.common import config, db
from myosa.rules import engine
from myosa.rules.geo import haversine_m
from tests.conftest import PATIENT_ID

P = PATIENT_ID
LAT, LON = 41.0478, 29.0083


def _hr(vals, start_min=8):
    for i, v in enumerate(vals):
        db.insert("vitals", {"patient_id": P, "ts": f"2026-12-05T16:{45 - start_min + i * 2:02d}:00", "heart_rate": v})


def _loc(dlat, dlon=0.0, ts="2026-12-05T16:44:00"):
    db.insert("konumlar", {"hasta_id": P, "zaman": ts, "enlem": LAT + dlat, "boylam": LON + dlon})


def test_haversine():
    d = haversine_m(41.0505, 28.9938, 41.0505 + 0.01, 28.9938)
    assert 1100 < d < 1120


def test_hr_high_emergency_via_acil_baslat():
    _hr([125, 130, 128])
    ev = engine.check_heart_rate(P)
    assert ev[0]["type"] == "hr_high" and ev[0]["notified"]
    a = db.one("SELECT * FROM acil_olaylari")
    assert a["tetikleyici"] == "ai" and '"sinyal": "nabiz"' in a["kanit"]
    assert engine.check_heart_rate(P)[0]["notified"] is False     # acik olay: yenisi acilmaz
    assert len(db.query("SELECT * FROM acil_olaylari")) == 1
    assert db.query("SELECT * FROM bildirimler") == []


def test_hr_two_readings_not_sustained():
    _hr([130, 130])
    assert engine.check_heart_rate(P) == []


def test_hr_low():
    _hr([40, 42, 41])
    assert engine.check_heart_rate(P)[0]["type"] == "hr_low"


def test_yuksek_ama_tehlikesiz_turuncu_bildirim():
    _hr([100, 102, 101])  # varsayilan taban 72 -> >= 97
    ev = engine.check_heart_rate(P)
    assert ev[0]["type"] == "restlessness_signal" and ev[0]["notified"]
    b = db.one("SELECT * FROM bildirimler")
    assert (b["seviye"], b["kaynak"]) == ("turuncu", "ai")
    assert db.query("SELECT * FROM acil_olaylari") == []
    r = engine.evaluate(P)
    assert r["needs_agent"] is True and r["notifications"] == []     # ayni saatte tekrar yazilmaz
    assert len(db.query("SELECT * FROM bildirimler")) == 1


def test_baseline_median():
    for d in (1, 2, 3):
        db.insert("vitals", {"patient_id": P, "ts": f"2026-12-0{d}T08:00:00", "heart_rate": 60})
    assert engine.resting_baseline(P) == 60


def test_normal_hr_nothing():
    _hr([70, 72, 71])
    assert engine.evaluate(P) == {"events": [], "notifications": [], "needs_agent": False}


def test_konum_sqlite_disinda_turuncu_bir_kez():
    _loc(0.01, -0.01)  # ~1.1 km, hicbir bolgede degil
    r1 = engine.evaluate(P)
    assert r1["events"][0]["type"] == "left_safe_zone" and len(r1["notifications"]) == 1
    assert engine.evaluate(P)["notifications"] == []
    b = db.query("SELECT seviye, kaynak, sinyal FROM bildirimler")
    assert b == [{"seviye": "turuncu", "kaynak": "ai", "sinyal": "guvenli_bolge_disi"}]
    assert [c["tur"] for c in db.query("SELECT tur FROM hasta_ciktilari")] == ["sakinlestirme"]


def test_konum_guvenli_bolgede():
    _loc(0.0005)
    assert engine.check_location(P) == []


def test_konum_supabase_de_bos(monkeypatch):
    _loc(0.01, -0.01)
    monkeypatch.setattr(config, "backend", lambda: "supabase")
    assert engine.check_location(P) == []


def test_evaluate_ust_oturumun_saatini_korur():
    from myosa.common import session
    _hr([125, 130, 128])
    with session.oturum(P, "sistem", now="2026-12-05T16:45:00"):
        assert engine.evaluate(P)["events"][0]["type"] == "hr_high"
        assert session.current().agent_role == "sistem"
