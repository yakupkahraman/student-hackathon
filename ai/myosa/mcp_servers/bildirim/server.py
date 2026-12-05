"""bildirim: hastaya konusma, aileye bildirim, hatirlatma."""
from myosa.common import db, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.mcp_servers.bildirim.core import deliver

srv = RefakatServer("bildirim")

REMINDER_KINDS = ("medication", "meal", "water", "walk", "call", "other")
FIXED_KINDS = ("medication", "meal")


@srv.tool(write=True)
def speak_to_patient(message: str, calm_mode: bool = False) -> dict:
    """Hastaya sesli söylenecek cümleyi kaydeder. calm_mode=True sakinleştirici ton içindir."""
    s = session.current()
    r = deliver(s.patient_id, "patient", "info", message, s.agent_role)
    if r.get("ok"):
        r["calm_mode"] = bool(calm_mode)
    return r


@srv.tool(write=True)
def notify_family(message: str, level: str = "info") -> dict:
    """Aileye bildirim gönderir (info/warning). Acil (emergency) sadece kural motorundadır. Saatte en fazla 3 bildirim."""
    s = session.current()
    return deliver(s.patient_id, "family", level, message, s.agent_role)


@srv.tool(write=True)
def schedule_reminder(kind: str, message: str, at_time: str, fixed: bool = False) -> dict:
    """Hatırlatma kurar. kind: medication/meal/water/walk/call/other; at_time: 'HH:MM' veya ISO tarih-saat. İlaç ve yemek her zaman sabittir."""
    s = session.current()
    if kind not in REMINDER_KINDS:
        return err("invalid", f"kind şunlardan biri olmalı: {', '.join(REMINDER_KINDS)}")
    at = at_time.strip()
    if len(at) <= 5:  # HH:MM -> bugun
        at = f"{session.today()}T{at}:00" if len(at) == 5 and at[2] == ":" else at
    try:
        from datetime import datetime
        at = datetime.fromisoformat(at).isoformat(timespec="seconds")
    except ValueError:
        return err("invalid", f"at_time geçersiz: {at_time}")
    dup = db.one("SELECT id FROM reminders WHERE patient_id=? AND kind=? AND scheduled_for=? AND status='scheduled'",
                 (s.patient_id, kind, at))
    if dup:
        return ok(reminder_id=dup["id"], duplicate=True, scheduled_for=at, message="aynı saatte aynı türden hatırlatma zaten var")
    is_fixed = 1 if (kind in FIXED_KINDS or fixed) else 0
    rid = db.insert("reminders", {"patient_id": s.patient_id, "scheduled_for": at, "kind": kind, "message": message,
                                  "fixed": is_fixed, "status": "scheduled", "created_by": s.agent_role})
    return ok(reminder_id=rid, duplicate=False, scheduled_for=at, fixed=bool(is_fixed))


@srv.tool()
def list_notifications(since: str | None = None) -> dict:
    """Son bildirimleri listeler. since: ISO zaman (verilmezse son 24 saat)."""
    from datetime import timedelta
    s = session.current()
    since = since or (session.now() - timedelta(hours=24)).isoformat(timespec="seconds")
    rows = db.query("SELECT id, ts, audience, level, message, sent_by, status FROM notifications "
                    "WHERE patient_id=? AND ts>=? ORDER BY ts DESC", (s.patient_id, since))
    return ok(notifications=rows, count=len(rows))


if __name__ == "__main__":
    srv.run()
