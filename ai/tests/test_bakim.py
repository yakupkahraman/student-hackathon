import json

import pytest

from myosa.common import db, kaynak
from myosa.data.ortak_demo import AKSAM_ILAC_ID, SABAH_ILAC_ID
from myosa.mcp_servers.bakim import server as k
from tests.conftest import PATIENT_ID
from tests.helpers import call, stdio_server

YASAK = ("donepezil", " mg", "dose\"")


def _takvim(baslik, bas, bit=None, yer=None):
    db.insert("takvim", {"hasta_id": PATIENT_ID, "baslik": baslik, "baslangic": f"2026-12-05T{bas}:00",
                         "bitis": f"2026-12-05T{bit}:00" if bit else None, "yer_adi": yer})


def _gece(monkeypatch, saat="20:30:00"):
    monkeypatch.setenv("REFAKAT_NOW", f"2026-12-05T{saat}")


def test_schedule_ordering():
    _takvim("Zeynep ziyareti", "15:00", "16:00", "Ev")
    items = k.get_today_schedule()["items"]
    sirali = [i["time"] for i in items if i["time"]]
    assert sirali == sorted(sirali)
    assert items[-1]["time"] is not None or items[-1]["type"] == "routine"
    tur = {i["type"] for i in items}
    assert tur == {"medication", "routine", "calendar"}
    ilac = [i for i in items if i["type"] == "medication"]
    assert [(i["time"], i["title"], i["taken"]) for i in ilac] == [("09:00", "sabah ilacı", False), ("21:00", "akşam ilacı", False)]
    # saatli rutin ayristirilir, saatsiz olanlar sona gider
    assert any(i["type"] == "routine" and i["time"] == "08:30" for i in items)
    assert items[-1]["time"] is None


def test_current_activity_and_last_action():
    _takvim("Çay saati", "16:30", "17:15")
    kaynak.kayit_yaz("çay demliyordum", {"eylem": "çay demliyordum"})
    kaynak.kayit_yaz("tamam", {})
    r = k.get_current_activity()
    assert r["current"]["title"] == "Çay saati" and r["current"]["ends_at"] == "17:15"
    assert r["next"]["time"] == "21:00"
    assert r["son_eylem"]["eylem"] == "çay demliyordum"


def test_medication_status_and_label_match():
    st = k.get_medication_status("sabah")
    assert st["ok"] and [d["etiket"] for d in st["doses"]] == ["sabah ilacı"] and st["doses"][0]["taken"] is False
    assert len(k.get_medication_status()["doses"]) == 2
    assert k.get_medication_status("yok")["error"] == "not_found"


def test_log_taken_and_double_dose(monkeypatch):
    _gece(monkeypatch)
    r = k.log_medication_taken("akşam")
    assert r["ok"] and r["dose_time"] == "21:00" and r["taken_at"].endswith("20:30:00")
    r2 = k.log_medication_taken("akşam ilacı", "21:00")
    assert r2["error"] == "already_taken" and "20:30" in r2["message"] and "tekrar içmene gerek yok" in r2["message"]
    assert k.log_medication_taken()["error"] == "already_taken"   # ad yok: en yakin doz yine akşam
    st = k.get_medication_status("akşam")["doses"][0]
    assert st["taken"] is True and st["taken_at"] == "20:30"
    rows = db.query("SELECT ilac_saati_id, kaynak FROM ilac_kayitlari")
    assert rows == [{"ilac_saati_id": AKSAM_ILAC_ID, "kaynak": "hasta_beyan"}]


def test_log_taken_nearest_without_name(monkeypatch):
    monkeypatch.setenv("REFAKAT_NOW", "2026-12-05T09:20:00")
    r = k.log_medication_taken()
    assert r["ok"] and r["dose_time"] == "09:00"


def test_out_of_window_and_bad_time():
    # 16:45: sabah 465 dk, akşam 255 dk uzakta (>180)
    assert k.log_medication_taken()["error"] == "invalid"
    assert k.log_medication_taken("sabah")["error"] == "invalid"
    assert k.log_medication_taken("ilaç", "10:00")["error"] == "invalid"
    assert db.query("SELECT * FROM ilac_kayitlari") == []
    # saat verilirse pencere aranmaz
    assert k.log_medication_taken("ilaç", "09:00")["ok"]


def test_jwt_yok_dali(monkeypatch):
    monkeypatch.setattr(kaynak, "ilac_alindi", lambda ilac_saati_id, kaynak="hasta_beyan": {"durum": "jwt_yok"})
    r = k.log_medication_taken("sabah", "09:00")
    assert not r["ok"] and r["durum"] == "jwt_yok" and "İçtim" in r["message"]
    assert db.query("SELECT * FROM ilac_kayitlari") == []


def test_cikti_ilac_adi_ve_doz_icermez(monkeypatch):
    _gece(monkeypatch)
    ciktilar = [k.get_today_schedule(), k.get_current_activity(), k.get_medication_status(),
                k.log_medication_taken("akşam"), k.log_medication_taken("akşam")]
    s = json.dumps(ciktilar, ensure_ascii=False).lower()
    for y in YASAK:
        assert y not in s
    assert "doz" not in json.dumps(k.get_medication_status(), ensure_ascii=False).lower().replace("dose_time", "")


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


async def test_stdio_bakim(monkeypatch):
    _gece(monkeypatch)
    async with stdio_server("bakim", role="hasta") as s:
        r = await call(s, "log_medication_taken", {"medication_name": "akşam"})
        assert r["ok"]
        r = await call(s, "log_medication_taken", {"medication_name": "akşam"})
        assert r["error"] == "already_taken"
