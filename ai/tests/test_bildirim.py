import json

from myosa.common import db
from myosa.mcp_servers.bildirim import server as b
from myosa.mcp_servers.bildirim.core import deliver
from tests.helpers import call, stdio_server


def test_speak_and_list():
    r = b.speak_to_patient("Çay hazır", calm_mode=True)
    assert r["ok"] and r["calm_mode"]
    n = b.list_notifications()["notifications"]
    assert n[0]["audience"] == "patient" and n[0]["message"] == "Çay hazır"


def test_emergency_forbidden_for_agents(as_role):
    for role in ("gozetim", "sistem"):
        as_role(role)
        r = b.notify_family("Acil", level="emergency")
        assert not r["ok"] and r["error"] == "forbidden"
    assert db.query("SELECT * FROM notifications") == []


def test_emergency_allowed_for_kural_and_not_rate_limited():
    for i in range(5):
        assert deliver("p-ayse", "family", "emergency", f"acil {i}", "kural")["ok"]


def test_rate_limit_fourth_suppressed():
    for i in range(3):
        assert b.notify_family(f"bilgi {i}")["ok"]
    r = b.notify_family("bilgi 4", level="warning")
    assert r["error"] == "rate_limited"
    st = [x["status"] for x in db.query("SELECT status FROM notifications ORDER BY rowid")]
    assert st == ["sent", "sent", "sent", "suppressed"]
    # emergency etkilenmez
    assert deliver("p-ayse", "family", "emergency", "acil", "kural")["ok"]


def test_rate_limit_window_expires():
    for i in range(3):
        db.insert("notifications", {"patient_id": "p-ayse", "ts": "2026-12-05T15:00:00", "audience": "family",
                                    "level": "info", "message": "eski", "sent_by": "gozetim", "status": "sent"})
    assert b.notify_family("yeni")["ok"]


def test_invalid_level():
    assert b.notify_family("x", level="panic")["error"] == "invalid"


def test_schedule_reminder_fixed_and_duplicate():
    r = b.schedule_reminder("medication", "İlaç", "21:00")
    assert r["ok"] and r["fixed"] is True
    r2 = b.schedule_reminder("medication", "İlaç tekrar", "21:00")
    assert r2["ok"] and r2["duplicate"] and r2["reminder_id"] == r["reminder_id"]
    assert len(db.query("SELECT * FROM reminders")) == 1
    r3 = b.schedule_reminder("water", "Su", "17:00")
    assert r3["fixed"] is False
    assert b.schedule_reminder("water", "x", "bozuk")["error"] == "invalid"


async def test_stdio_bildirim():
    async with stdio_server("bildirim", role="gozetim") as s:
        r = await call(s, "notify_family", {"message": "selam", "level": "emergency"})
        assert r["error"] == "forbidden"
        r = await call(s, "notify_family", {"message": "selam", "level": "info"})
        assert r["ok"]
        r = await call(s, "list_notifications", {})
        assert r["error"] == "forbidden"  # gozetim rolunun izin listesinde yok
    assert len(db.query("SELECT * FROM notifications")) == 1
