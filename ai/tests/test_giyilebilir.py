import asyncio
from datetime import datetime, timedelta

from myosa.common import db
from myosa.mcp_servers.giyilebilir import server as srv
from tests.conftest import PATIENT_ID
from tests.helpers import call, stdio_server

PID = PATIENT_ID
NOW = datetime.fromisoformat("2026-12-05T16:45:00")


def seed():
    for i in range(1, 8):
        d = (NOW.date() - timedelta(days=i)).isoformat()
        for h in range(8, 20):
            db.insert("vitals", {"patient_id": PID, "ts": f"{d}T{h:02d}:00:00", "heart_rate": 64 + h % 4, "steps": 100})
    for m, hr in ((-50, 95), (-30, 100), (-10, 105)):
        db.insert("vitals", {"patient_id": PID, "ts": (NOW + timedelta(minutes=m)).isoformat(timespec="seconds"),
                             "heart_rate": hr, "steps": 40})
    db.insert("vitals", {"patient_id": PID, "ts": "2026-12-05T09:00:00", "heart_rate": 66, "steps": 500})
    db.insert("sleep_sessions", {"patient_id": PID, "date": "2026-12-05", "minutes": 360, "awakenings": 3})


def test_heart_rate():
    seed()
    r = srv.get_heart_rate(60)
    assert r["ok"] and r["olcum_sayisi"] == 3 and r["ortalama"] == 100
    assert r["yukselme"] > 20 and r["durum"] == "yuksek" and r["kaynak"] == "simulasyon"


def test_heart_rate_bos():
    assert srv.get_heart_rate(60)["error"] == "insufficient_data"


def test_summary_sleep_activity():
    seed()
    s = srv.get_vitals_summary()
    assert s["nabiz_min"] == 66 and s["nabiz_maks"] == 105 and s["adim"] == 620 and s["kaynak"] == "simulasyon"
    sl = srv.get_sleep()
    assert sl["uyku_dk"] == 360 and sl["uyanma"] == 3 and sl["uyku_saat"] == 6.0
    a = srv.get_activity()
    assert a["kaynak"] == sl["kaynak"] == "simulasyon"
    assert a["toplam"] == 620 and {"saat": 9, "adim": 500} in a["saatlik"]
    assert srv.get_sleep("2020-01-01")["error"] == "insufficient_data"


def test_stdio():
    seed()

    async def go():
        async with stdio_server("giyilebilir", role="gozetim") as s:
            r = await call(s, "get_sleep", {})
            assert r["ok"] and r["uyku_dk"] == 360
    asyncio.run(go())
