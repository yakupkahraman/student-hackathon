"""Bildirim cekirdegi: kritik kurallar (acil sadece 'kural', aile bildirim siniri) burada uygulanir."""
from datetime import timedelta

from myosa.common import db, session
from myosa.common.errors import err, ok

LEVELS = ("info", "warning", "emergency")
AUDIENCES = ("patient", "family")
FAMILY_LIMIT = 3
FAMILY_WINDOW_MIN = 60


def deliver(patient_id: str, audience: str, level: str, message: str, sent_by: str) -> dict:
    if audience not in AUDIENCES:
        return err("invalid", f"audience 'patient' veya 'family' olmali: {audience}")
    if level not in LEVELS:
        return err("invalid", f"level info/warning/emergency olmali: {level}")
    if not message or not message.strip():
        return err("invalid", "mesaj bos olamaz")
    if level == "emergency" and sent_by != "kural":
        return err("forbidden", "acil bildirimi sadece kural motoru gonderebilir; en fazla 'warning' kullanin")

    now = session.now()
    row = {"patient_id": patient_id, "ts": now.isoformat(timespec="seconds"), "audience": audience,
           "level": level, "message": message.strip(), "sent_by": sent_by, "status": "sent"}

    if audience == "family" and level in ("info", "warning"):
        since = (now - timedelta(minutes=FAMILY_WINDOW_MIN)).isoformat(timespec="seconds")
        n = db.one(
            "SELECT COUNT(*) AS n FROM notifications WHERE patient_id=? AND audience='family' "
            "AND level IN ('info','warning') AND status='sent' AND ts>=?", (patient_id, since))["n"]
        if n >= FAMILY_LIMIT:
            row["status"] = "suppressed"
            nid = db.insert("notifications", row)
            return err("rate_limited",
                       f"son {FAMILY_WINDOW_MIN} dakikada aileye {FAMILY_LIMIT} bildirim gonderildi; bu bildirim bastirildi",
                       notification_id=nid, status="suppressed")

    nid = db.insert("notifications", row)
    return ok(notification_id=nid, audience=audience, level=level, status="sent")
