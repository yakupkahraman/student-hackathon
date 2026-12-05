"""Kural motoru: model degil, sabit kod. Simule giyilebilir veriden (ai.vitals) nabiz kurallarini isletir.

Konum kurallari artik veritabaninda (K-kurallari, supabase/migrations/20261205160000_kural_motoru.sql);
``check_location`` yalnizca SQLite (yerel demo) arka ucunda calisir, Supabase'de bos doner.

Ortak veri yazimi ``myosa.common.kaynak`` uzerinden yapilir; bunun icin fonksiyonlar ``kural`` rolunde
bir oturum acar (zaman bir ust oturumdan ya da ortamdan korunur).
"""
import statistics
from contextlib import contextmanager
from datetime import timedelta

from myosa.common import config, db, kaynak, session
from myosa.rules.geo import bolge_icinde, en_yakin_bolge, ev_ile

HR_HIGH, HR_LOW, MIN_READINGS = 120, 45, 3
RESTLESS_DELTA, DEFAULT_RESTING = 25, 72


def _iso(dt) -> str:
    return dt.isoformat(timespec="seconds")


@contextmanager
def _oturum(patient_id: str):
    with session.oturum(patient_id, "kural", now=session.now(), user_jwt=session.user_jwt()):
        yield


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
    with _oturum(patient_id):
        if all(h > HR_HIGH for h in last) or all(h < HR_LOW for h in last):
            kind = "hr_high" if last[0] > HR_HIGH else "hr_low"
            ev = {"type": kind, "heart_rate": last[0], "readings": last, "notified": False}
            r = kaynak.acil_baslat({"sinyal": "nabiz", "tur": kind, "nabiz": last[0], "olcumler": last})
            ev["notified"] = bool(r["yeni"])           # acik acil olay varsa yenisi acilmaz
            if ev["notified"]:
                ev["notification"] = {"tur": "acil", "olay_id": r["olay_id"], "yeni": True, "level": "emergency"}
            return [ev]
        base = resting_baseline(patient_id)
        if all(h >= base + RESTLESS_DELTA for h in last):
            ev = {"type": "restlessness_signal", "heart_rate": last[0], "baseline": base, "readings": last,
                  "notified": False}
            saat = _iso(now)[:13]                       # saatte bir kez
            r = kaynak.bildirim_yaz(
                "turuncu", "nabiz_yuksek", "Nabız yüksek seyrediyor",
                f"Nabız dinlenme düzeyinin belirgin üstünde ({last[0]} atım/dk). Huzursuz olabilir; yanında olmanız iyi gelebilir.",
                {"sinyal": "nabiz", "nabiz": last[0], "saat": saat})
            ev["notified"] = r["yazildi"]
            if r["yazildi"]:
                ev["notification"] = {"tur": "bildirim", "id": r["id"], "level": "turuncu"}
            return [ev]
    return []


def check_location(patient_id: str) -> list[dict]:
    """Yerel demo (SQLite): son konum hicbir guvenli bolgede degilse aileye turuncu bildirim + hastaya sakin cikti.

    Supabase'de konum kurallari veritabaninda calisir; burada hicbir sey yapilmaz.
    """
    if config.backend() != "sqlite":
        return []
    now = session.now()
    with _oturum(patient_id):
        ev = kaynak.ev()
        simdi = _iso(now)
        pts = [k for k in kaynak.konumlar() if k["zaman"] <= simdi]
        if not pts or ev["enlem"] is None:
            return []
        loc = pts[-1]
        bl = ev_ile(kaynak.guvenli_bolgeler(), ev)
        hm = loc["zaman"][11:16]
        if bolge_icinde(bl, loc["enlem"], loc["boylam"], hm):
            return []
        yakin, kenar = en_yakin_bolge(bl, loc["enlem"], loc["boylam"], hm)
        e = {"type": "left_safe_zone", "outside_m": round(kenar), "nearest_zone": yakin["ad"] if yakin else None,
             "location_ts": loc["zaman"], "notified": False}
        yarim = f"{simdi[:13]}:{'00' if int(simdi[14:16]) < 30 else '30'}"   # 30 dk dilimi
        r = kaynak.bildirim_yaz(
            "turuncu", "guvenli_bolge_disi", "Güvenli bölge dışında",
            f"Güvenli bölgelerin yaklaşık {round(kenar)} m dışında görünüyor. Lütfen kontrol edin.",
            {"sinyal": "konum", "dilim": yarim})
        if r["yazildi"]:
            kaynak.cikti_yaz("sakinlestirme", "Merak etmeyin, her şey yolunda. Şimdi birlikte sakince eve dönelim.")
            e["notified"] = True
            e["notification"] = {"tur": "bildirim", "id": r["id"], "level": "turuncu"}
        return [e]


def evaluate(patient_id: str) -> dict:
    events = check_heart_rate(patient_id) + check_location(patient_id)
    notifications = [e["notification"] for e in events if e.get("notified")]
    needs_agent = any(e["type"] == "restlessness_signal" for e in events)
    return {"events": events, "notifications": notifications, "needs_agent": needs_agent}
