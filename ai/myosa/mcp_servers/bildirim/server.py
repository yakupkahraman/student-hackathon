"""bildirim: hastaya konusma, aileye bildirim (sari/turuncu), hatirlatma.

Kritik kurallar burada uygulanir: AI kirmizi bildirim yazamaz, acil yalnizca 'kural' rolunden
``kaynak.acil_baslat`` ile baslar, aileye AI bildirimi 60 dakikada en fazla 3.
"""
from datetime import datetime, timedelta

from myosa.common import db, kaynak, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer

srv = RefakatServer("bildirim")

REMINDER_KINDS = ("medication", "meal", "water", "walk", "call", "other")
FIXED_KINDS = ("medication", "meal")
SEVIYE = {"info": "sari", "warning": "turuncu"}
FAMILY_LIMIT = 3
FAMILY_WINDOW_MIN = 60
SINYAL = "ai_gozetim"


def _baslik(mesaj: str, n: int = 60) -> str:
    m = " ".join(mesaj.split())
    if len(m) <= n:
        return m
    kes = m[:n].rsplit(" ", 1)[0] or m[:n]
    return kes.rstrip(",.;:") + "…"


def _iso(v) -> str:
    return v.isoformat(timespec="seconds") if isinstance(v, datetime) else str(v)


@srv.tool(write=True)
def speak_to_patient(message: str, calm_mode: bool = False) -> dict:
    """Hastaya söylenecek cümleyi iletir. Sohbet içindeyse metin cevaba girer; değilse hastanın ekranına yazılır. calm_mode=True sakinleştirici ton içindir."""
    if not message or not message.strip():
        return err("invalid", "mesaj boş olamaz")
    msg = message.strip()
    if session.current().conversation_id:
        return ok(message=msg, calm_mode=bool(calm_mode), teslim="sohbet", status="sent")
    cid = kaynak.cikti_yaz("sakinlestirme" if calm_mode else "hatirlatma", msg)
    return ok(message=msg, calm_mode=bool(calm_mode), teslim="ekran", cikti_id=cid, status="sent")


@srv.tool(write=True)
def notify_family(message: str, level: str = "info") -> dict:
    """Aileye bildirim gönderir (info/warning). Acil (emergency) sadece kural motorundadır. Saatte en fazla 3 bildirim."""
    s = session.current()
    if level not in ("info", "warning", "emergency"):
        return err("invalid", f"level info/warning/emergency olmalı: {level}")
    if not message or not message.strip():
        return err("invalid", "mesaj boş olamaz")
    msg = message.strip()
    if level == "emergency":
        if s.agent_role != "kural":
            return err("forbidden", "acil bildirimi sadece kural motoru gönderebilir; en fazla 'warning' kullanın")
        r = kaynak.acil_baslat({"neden": msg})
        return ok(audience="family", level="emergency", olay_id=r["olay_id"], yeni=r["yeni"], status="sent")
    since = _iso(session.now() - timedelta(minutes=FAMILY_WINDOW_MIN))
    son = db.query("SELECT olusturuldu FROM bildirimler WHERE hasta_id=? AND kaynak='ai' "
                   "ORDER BY olusturuldu DESC LIMIT 10", (s.patient_id,))
    if sum(1 for r in son if str(kaynak.yerel(r["olusturuldu"])) >= since) >= FAMILY_LIMIT:
        return err("rate_limited", f"son {FAMILY_WINDOW_MIN} dakikada aileye {FAMILY_LIMIT} bildirim gönderildi; bu bildirim yazılmadı",
                   status="suppressed")
    r = kaynak.bildirim_yaz(SEVIYE[level], SINYAL, _baslik(msg), msg, {"mesaj": msg, "gun": session.today()})
    if not r["yazildi"]:
        return ok(audience="family", level=level, duplicate=True, status="duplicate",
                  message="aynı bildirim bugün zaten gönderildi")
    return ok(notification_id=r["id"], audience="family", level=level, seviye=SEVIYE[level], status="sent")


@srv.tool(write=True)
def schedule_reminder(kind: str, message: str, at_time: str, fixed: bool = False) -> dict:
    """Hatırlatma kurar. kind: medication/meal/water/walk/call/other; at_time: 'HH:MM' veya ISO tarih-saat. İlaç ve yemek her zaman sabittir."""
    s = session.current()
    if kind not in REMINDER_KINDS:
        return err("invalid", f"kind şunlardan biri olmalı: {', '.join(REMINDER_KINDS)}")
    at = at_time.strip()
    if len(at) == 5 and at[2] == ":":  # HH:MM -> bugun
        at = f"{session.today()}T{at}:00"
    try:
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
    """Son bildirimleri (aileye) ve hastaya yazılan çıktıları listeler. since: ISO zaman (verilmezse son 24 saat)."""
    pid = session.current().patient_id
    since = since or _iso(session.now() - timedelta(hours=24))
    out = []
    for r in db.query("SELECT id, seviye, kaynak, sinyal, baslik, metin, olusturuldu, durum FROM bildirimler "
                      "WHERE hasta_id=? ORDER BY olusturuldu DESC LIMIT 100", (pid,)):
        out.append({"id": str(r["id"]), "ts": kaynak.yerel(r["olusturuldu"]), "audience": "family", "level": r["seviye"],
                    "title": r["baslik"], "message": r["metin"], "sent_by": r["kaynak"], "status": r["durum"]})
    for r in db.query("SELECT id, tur, metin, olusturuldu, okundu_zamani FROM hasta_ciktilari "
                      "WHERE hasta_id=? ORDER BY olusturuldu DESC LIMIT 100", (pid,)):
        out.append({"id": str(r["id"]), "ts": kaynak.yerel(r["olusturuldu"]), "audience": "patient", "level": "info",
                    "kind": r["tur"], "message": r["metin"], "sent_by": "ai",
                    "status": "okundu" if r["okundu_zamani"] else "bekliyor"})
    out = sorted((o for o in out if str(o["ts"]) >= since), key=lambda o: o["ts"], reverse=True)
    return ok(notifications=out, count=len(out))


def teslim_et_bekleyen_hatirlatmalar(simdi: str | datetime | None = None) -> dict:
    """Vakti gelmiş hatırlatmaları hastanın ekranına yazar ve 'delivered' işaretler (servis, sinyal taramasında çağırır).

    Oturum (hasta) bağlamında çağrılmalıdır. Döner: {"ok", "teslim_edilen": int, "hatirlatmalar": [...]}.
    """
    pid = session.current().patient_id
    s = _iso(simdi) if simdi is not None else session.now_iso()
    rows = db.query("SELECT id, kind, message, scheduled_for FROM reminders WHERE patient_id=? AND status='scheduled' "
                    "AND scheduled_for <= ? ORDER BY scheduled_for", (pid, s))
    teslim = []
    for r in rows:
        if db.execute("UPDATE reminders SET status='delivered' WHERE id=? AND status='scheduled'", (r["id"],)) == 0:
            continue  # baska bir tarama aldi
        cid = kaynak.cikti_yaz("hatirlatma", r["message"])
        teslim.append({"reminder_id": str(r["id"]), "kind": r["kind"], "message": r["message"],
                       "scheduled_for": r["scheduled_for"], "cikti_id": cid})
    return ok(teslim_edilen=len(teslim), hatirlatmalar=teslim)


if __name__ == "__main__":
    srv.run()
