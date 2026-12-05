from myosa.common import db
from myosa.rules import engine
from myosa.rules.geo import haversine_m

P = "p-ayse"


def _hr(vals, start_min=8):
    for i, v in enumerate(vals):
        db.insert("vitals", {"patient_id": P, "ts": f"2026-12-05T16:{45 - start_min + i * 2:02d}:00", "heart_rate": v})


def _loc(lat, lon, ts="2026-12-05T16:44:00"):
    db.insert("locations", {"patient_id": P, "ts": ts, "lat": lat, "lon": lon})


def test_haversine():
    d = haversine_m(41.0505, 28.9938, 41.0505 + 0.01, 28.9938)
    assert 1100 < d < 1120


def test_hr_high_emergency():
    _hr([125, 130, 128])
    ev = engine.check_heart_rate(P)
    assert ev[0]["type"] == "hr_high" and ev[0]["notified"]
    n = db.one("SELECT * FROM notifications")
    assert n["level"] == "emergency" and n["sent_by"] == "kural" and n["audience"] == "family"
    engine.check_heart_rate(P)  # tekrar bildirmez
    assert len(db.query("SELECT * FROM notifications")) == 1


def test_hr_two_readings_not_sustained():
    _hr([130, 130])
    assert engine.check_heart_rate(P) == []


def test_hr_low():
    _hr([40, 42, 41])
    assert engine.check_heart_rate(P)[0]["type"] == "hr_low"


def test_restlessness_signal_no_notification():
    _hr([100, 102, 101])  # default baseline 72 -> >= 97
    ev = engine.check_heart_rate(P)
    assert ev[0]["type"] == "restlessness_signal" and db.query("SELECT * FROM notifications") == []
    assert engine.evaluate(P)["needs_agent"] is True


def test_baseline_median():
    for d in (1, 2, 3):
        db.insert("vitals", {"patient_id": P, "ts": f"2026-12-0{d}T08:00:00", "heart_rate": 60})
    assert engine.resting_baseline(P) == 60


def test_normal_hr_nothing():
    _hr([70, 72, 71])
    assert engine.evaluate(P) == {"events": [], "notifications": [], "needs_agent": False}


def test_safe_zone_exit_once():
    _loc(41.0505 + 0.01, 28.9938)  # ~1.1 km
    r1 = engine.evaluate(P)
    assert r1["events"][0]["type"] == "left_safe_zone" and len(r1["notifications"]) == 1
    r2 = engine.evaluate(P)
    assert r2["notifications"] == []
    rows = db.query("SELECT audience, level, sent_by FROM notifications ORDER BY rowid")
    assert [(r["audience"], r["level"]) for r in rows] == [("family", "emergency"), ("patient", "info")]
    assert all(r["sent_by"] == "kural" for r in rows)


def test_inside_zone():
    _loc(41.0506, 28.9939)
    assert engine.check_location(P) == []
