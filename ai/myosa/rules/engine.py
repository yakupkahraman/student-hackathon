"""Kural motoru: model degil, sabit kod. Acil durumlari tespit eder ve 'kural' olarak bildirir.

Tum fonksiyonlar patient_id'yi acik alir; saat icin session.now() (REFAKAT_NOW) kullanilir.
"""
import statistics
from datetime import timedelta

from myosa.common import db, session
from myosa.mcp_servers.bildirim.core import deliver
from myosa.rules.geo import haversine_m

HR_HIGH, HR_LOW, MIN_READINGS = 120, 45, 3
RESTLESS_DELTA, DEFAULT_RESTING = 25, 72
HR_TAG = "Nabız uyarısı"
LOC_TAG = "Güvenli bölge dışı"
DEDUPE_MIN = 30


def _iso(dt) -> str:
    return dt.isoformat(timespec="seconds")


def _recently_notified(patient_id: str, tag: str, minutes: int = DEDUPE_MIN) -> bool:
    since = _iso(session.now() - timedelta(minutes=minutes))
    return db.one("SELECT 1 AS x FROM notifications WHERE patient_id=? AND sent_by='kural' AND level='emergency' "
                  "AND audience='family' AND message LIKE ? AND ts>=?", (patient_id, tag + "%", since)) is not None


def resting_baseline(patient_id: str) -> float:
    since = _iso(session.now() - timedelta(days=7))
    rows = db.query("SELECT ts, heart_rate FROM vitals WHERE patient_id=? AND ts>=? AND heart_rate IS NOT NULL",
                    (patient_id, since))
    vals = [r["heart_rate"] for r in rows if 6 <= int(r["ts"][11:13]) < 12]
    return float(statistics.median(vals)) if vals else float(DEFAULT_RESTING)


def check_heart_rate(patient_id: str) -> list[dict]:
    now = session.now()
    rows = db.query("SELECT ts, heart_rate FROM vitals WHERE patient_id=? AND ts>? AND ts<=? AND heart_rate IS NOT NULL "
                    "ORDER BY ts DESC", (patient_id, _iso(now - timedelta(minutes=10)), _iso(now)))
    last = [r["heart_rate"] for r in rows[:MIN_READINGS]]
    if len(last) < MIN_READINGS:
        return []
    events: list[dict] = []
    if all(h > HR_HIGH for h in last) or all(h < HR_LOW for h in last):
        kind = "hr_high" if last[0] > HR_HIGH else "hr_low"
        ev = {"type": kind, "heart_rate": last[0], "readings": last, "notified": False}
        if not _recently_notified(patient_id, HR_TAG):
            word = "yüksek" if kind == "hr_high" else "düşük"
            r = deliver(patient_id, "family", "emergency",
                        f"{HR_TAG}: nabız {word} ({last[0]} atım/dk, son {MIN_READINGS} ölçüm). Lütfen hemen kontrol edin.", "kural")
            ev["notified"] = bool(r.get("ok"))
            ev["notification"] = r
        events.append(ev)
        return events
    base = resting_baseline(patient_id)
    if all(h >= base + RESTLESS_DELTA for h in last):
        events.append({"type": "restlessness_signal", "heart_rate": last[0], "baseline": base, "readings": last})
    return events


def check_location(patient_id: str) -> list[dict]:
    p = db.one("SELECT home_lat, home_lon, safe_radius_m FROM patients WHERE id=?", (patient_id,))
    loc = db.one("SELECT * FROM locations WHERE patient_id=? AND ts<=? ORDER BY ts DESC LIMIT 1",
                 (patient_id, _iso(session.now())))
    if not p or not loc or p["home_lat"] is None:
        return []
    dist = haversine_m(p["home_lat"], p["home_lon"], loc["lat"], loc["lon"])
    radius = p["safe_radius_m"] or 300
    if dist <= radius:
        return []
    ev = {"type": "left_safe_zone", "distance_m": round(dist), "radius_m": radius, "location_ts": loc["ts"], "notified": False}
    if not _recently_notified(patient_id, LOC_TAG):
        fam = deliver(patient_id, "family", "emergency",
                      f"{LOC_TAG}: evden yaklaşık {round(dist)} m uzakta (sınır {round(radius)} m). Lütfen hemen kontrol edin.", "kural")
        deliver(patient_id, "patient", "info",
                "Merak etmeyin, her şey yolunda. Şimdi birlikte sakince eve dönelim.", "kural")
        ev["notified"] = bool(fam.get("ok"))
        ev["notification"] = fam
    return [ev]


def evaluate(patient_id: str) -> dict:
    events = check_heart_rate(patient_id) + check_location(patient_id)
    notifications = [e["notification"] for e in events if e.get("notified")]
    needs_agent = any(e["type"] == "restlessness_signal" for e in events)
    return {"events": events, "notifications": notifications, "needs_agent": needs_agent}
