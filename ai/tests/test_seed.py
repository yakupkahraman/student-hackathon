from myosa.common import db, session
from myosa.data import wearable_sim
from myosa.data.seed import seed


def test_seed_counts():
    c = seed()
    assert c["patients"] == 21 and c["research_consent"] == 21
    assert db.one("SELECT COUNT(*) n FROM research_consent WHERE consent=1")["n"] == 21
    assert c["persons"] == 5 and c["medications"] == 2 and c["routines"] == 7 and c["guidance"] >= 15
    assert db.one("SELECT COUNT(*) n FROM vitals WHERE patient_id='p-ayse'")["n"] > 1500
    med = db.one("SELECT * FROM medication_logs WHERE patient_id='p-ayse' AND date='2026-12-05' AND scheduled_time='09:00'")
    assert med and med["taken_at"].startswith("2026-12-05T09")
    assert not db.one("SELECT 1 x FROM medication_logs WHERE date='2026-12-05' AND scheduled_time='21:00'")
    days = db.query("SELECT DISTINCT substr(ts,1,10) d FROM observations WHERE patient_id='p-ayse'")
    assert len(days) >= 21
    assert db.one("SELECT MAX(ts) m FROM vitals WHERE patient_id='p-ayse'")["m"] <= "2026-12-05T16:45:00"
    assert db.one("SELECT COUNT(*) n FROM observations WHERE kind='wandering' AND patient_id='p-ayse'")["n"] == 1


def test_seed_evening_cluster_and_today_worse():
    seed()
    ev = db.one("SELECT COUNT(*) n FROM observations WHERE patient_id='p-ayse' AND kind='agitation' AND substr(ts,12,2) BETWEEN '17' AND '20'")["n"]
    tot = db.one("SELECT COUNT(*) n FROM observations WHERE patient_id='p-ayse' AND kind='agitation'")["n"]
    assert ev / tot > 0.7
    hr_early = db.one("SELECT AVG(heart_rate) a FROM vitals WHERE patient_id='p-ayse' AND ts BETWEEN '2026-12-05T13:00' AND '2026-12-05T15:59'")["a"]
    hr_late = db.one("SELECT AVG(heart_rate) a FROM vitals WHERE patient_id='p-ayse' AND ts BETWEEN '2026-12-05T16:20' AND '2026-12-05T16:45'")["a"]
    assert hr_late > hr_early + 5


def test_seed_is_repeatable_and_deterministic():
    c1 = seed()
    c2 = seed()
    assert c1 == c2


def test_wearable_sim():
    seed()
    rows = wearable_sim.simulate("p-ayse", "2026-12-05T17:00:00", 20, "rising")
    assert len(rows) == 20 and rows[-1]["heart_rate"] > rows[0]["heart_rate"] + 15
    assert db.one("SELECT COUNT(*) n FROM vitals WHERE ts >= '2026-12-05T17:00:00'")["n"] == 20
    assert max(r["heart_rate"] for r in wearable_sim.simulate("p-ayse", "2026-12-05T18:00:00", 20, "spike")) > 100
