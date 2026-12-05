import json

from myosa.common import db
from myosa.mcp_servers.bakim import server as k
from tests.helpers import call, stdio_server


def _med(name="Donepezil", times=("09:00", "17:00"), window=120):
    return db.insert("medications", {"patient_id": "p-ayse", "name": name, "dose": "5 mg",
                                     "times": json.dumps(list(times)), "window_minutes": window, "active": 1})


def _routines():
    for t, title, dur, kind in [("18:00", "Akşam yemeği", 45, "meal"), ("16:30", "Çay saati", 30, "activity"),
                                ("08:00", "Kahvaltı", 30, "meal")]:
        db.insert("routines", {"patient_id": "p-ayse", "title": title, "time": t, "duration_minutes": dur, "kind": kind})


def test_schedule_ordering():
    _med(); _routines()
    items = k.get_today_schedule()["items"]
    times = [i["time"] for i in items]
    assert times == sorted(times) == ["08:00", "09:00", "16:30", "17:00", "18:00"]
    assert [i["type"] for i in items][1] == "medication"


def test_current_activity():
    _routines()
    r = k.get_current_activity()
    assert r["current"]["title"] == "Çay saati" and r["next"]["title"] == "Akşam yemeği"


def test_medication_status_and_name_match():
    _med("Dönepezil")
    st = k.get_medication_status("donepezil")
    assert st["ok"] and [d["taken"] for d in st["doses"]] == [False, False]
    assert k.get_medication_status("yok")["error"] == "not_found"


def test_log_taken_and_double_dose():
    _med()
    r = k.log_medication_taken("DONEPEZİL")  # 16:45 -> 17:00 dozu
    assert r["ok"] and r["dose_time"] == "17:00"
    r2 = k.log_medication_taken("donepezil", "17:00")
    assert r2["error"] == "already_taken" and "2026-12-05T16:45:00" in r2["message"]
    r3 = k.log_medication_taken("donepezil")
    assert r3["error"] == "already_taken"
    assert k.get_medication_status("donepezil")["doses"][1]["taken"] is True
    assert len(db.query("SELECT * FROM medication_logs")) == 1


def test_out_of_window_invalid():
    _med(times=("09:00",), window=60)
    assert k.log_medication_taken("donepezil")["error"] == "invalid"
    assert k.log_medication_taken("donepezil", "09:00")["error"] == "invalid"
    assert k.log_medication_taken("donepezil", "10:00")["error"] == "invalid"
    assert db.query("SELECT * FROM medication_logs") == []


def test_record_observation_audit():
    r = k.record_observation("agitation", 2, "huzursuz")
    assert r["ok"]
    assert db.one("SELECT severity FROM observations")["severity"] == 2
    a = db.one("SELECT * FROM audit_log WHERE tool='record_observation'")
    assert a["server"] == "bakim" and a["agent_role"] == "sistem"
    assert k.record_observation("bogus")["error"] == "invalid"


def test_hasta_cannot_record_observation(as_role):
    as_role("hasta")
    assert k.record_observation("mood")["error"] == "forbidden"


async def test_stdio_bakim():
    _med()
    async with stdio_server("bakim", role="hasta") as s:
        r = await call(s, "log_medication_taken", {"medication_name": "donepezil"})
        assert r["ok"]
        r = await call(s, "log_medication_taken", {"medication_name": "donepezil"})
        assert r["error"] == "already_taken"
