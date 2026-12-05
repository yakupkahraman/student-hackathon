"""bakim: ilac, rutin ve gozlem kayitlari."""
import json
import unicodedata
from datetime import datetime, timedelta

from myosa.common import db, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer

srv = RefakatServer("bakim")


def _fold(s: str) -> str:
    s = (s or "").replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


def _at(date: str, hhmm: str) -> datetime:
    return datetime.fromisoformat(f"{date}T{hhmm}:00")


def _meds(pid: str, name: str | None = None) -> list[dict]:
    rows = db.query("SELECT * FROM medications WHERE patient_id=? AND active=1", (pid,))
    if name:
        q = _fold(name)
        rows = [r for r in rows if q in _fold(r["name"])]
    return rows


def _taken_map(pid: str, date: str) -> dict:
    return {(l["medication_id"], l["scheduled_time"]): l
            for l in db.query("SELECT * FROM medication_logs WHERE patient_id=? AND date=?", (pid, date))}


def _doses(pid: str, date: str, name: str | None = None) -> list[dict]:
    taken = _taken_map(pid, date)
    out = []
    for m in _meds(pid, name):
        for t in json.loads(m["times"]):
            log = taken.get((m["id"], t))
            out.append({"medication_id": m["id"], "name": m["name"], "dose": m["dose"], "time": t,
                        "window_minutes": m["window_minutes"] or 120,
                        "taken": log is not None, "taken_at": log["taken_at"] if log else None})
    return sorted(out, key=lambda d: d["time"])


@srv.tool()
def get_today_schedule() -> dict:
    """Bugünün ilaçlarını (alındı/alınmadı) ve rutinlerini saat sırasıyla verir."""
    pid, today = session.current().patient_id, session.today()
    items = [{"type": "medication", "time": d["time"], "title": f"{d['name']} {d['dose'] or ''}".strip(),
              "taken": d["taken"], "taken_at": d["taken_at"]} for d in _doses(pid, today)]
    for r in db.query("SELECT * FROM routines WHERE patient_id=?", (pid,)):
        items.append({"type": "routine", "time": r["time"], "title": r["title"], "kind": r["kind"],
                      "duration_minutes": r["duration_minutes"]})
    items.sort(key=lambda i: (i["time"], i["type"]))
    return ok(date=today, items=items)


@srv.tool()
def get_current_activity() -> dict:
    """Şu an yapılması gereken rutini ve sıradakini verir ("Ne yapıyordum?")."""
    pid, now = session.current().patient_id, session.now()
    today = session.today()
    routines = sorted(db.query("SELECT * FROM routines WHERE patient_id=?", (pid,)), key=lambda r: r["time"])
    current = nxt = None
    for r in routines:
        start = _at(today, r["time"])
        end = start + timedelta(minutes=r["duration_minutes"] or 30)
        if start <= now < end:
            current = {"title": r["title"], "time": r["time"], "kind": r["kind"], "ends_at": end.strftime("%H:%M")}
        elif start > now and nxt is None:
            nxt = {"title": r["title"], "time": r["time"], "kind": r["kind"]}
    return ok(now=now.strftime("%H:%M"), current=current, next=nxt)


@srv.tool()
def get_medication_status(name: str | None = None) -> dict:
    """"İlacımı içtim mi?": bugünkü her doz için alındı mı, ne zaman. name verilirse sadece o ilaç."""
    pid = session.current().patient_id
    doses = _doses(pid, session.today(), name)
    if name and not doses:
        return err("not_found", f"'{name}' adlı ilaç bulunamadı")
    return ok(doses=doses, all_taken=all(d["taken"] for d in doses) if doses else True)


@srv.tool(write=True)
def log_medication_taken(medication_name: str, dose_time: str | None = None) -> dict:
    """İlacın alındığını kaydeder. Aynı doz bugün alınmışsa already_taken (çift doz engeli). dose_time 'HH:MM'; verilmezse şu anki saate uyan doz."""
    s = session.current()
    now, today = session.now(), session.today()
    meds = _meds(s.patient_id, medication_name)
    if not meds:
        return err("not_found", f"'{medication_name}' adlı ilaç bulunamadı")
    if len(meds) > 1:
        return err("ambiguous", "birden çok ilaç eşleşti", candidates=[m["name"] for m in meds])
    m = meds[0]
    times = json.loads(m["times"])
    window = m["window_minutes"] or 120
    if dose_time:
        dose_time = dose_time.strip()
        if dose_time not in times:
            return err("invalid", f"{m['name']} için {dose_time} dozu yok", times=times)
    else:
        cands = [t for t in times if abs((now - _at(today, t)).total_seconds()) <= window * 60]
        if not cands:
            return err("invalid", f"{m['name']} için şu an doz penceresinde değil", times=times, window_minutes=window)
        dose_time = min(cands, key=lambda t: abs((now - _at(today, t)).total_seconds()))
    prior = _taken_map(s.patient_id, today).get((m["id"], dose_time))
    if prior:
        return err("already_taken", f"{m['name']} {dose_time} dozu bugün {prior['taken_at']} zamanında zaten alındı",
                   taken_at=prior["taken_at"], dose_time=dose_time)
    if abs((now - _at(today, dose_time)).total_seconds()) > window * 60:
        return err("invalid", f"{m['name']} {dose_time} dozunun penceresi ({window} dk) dışında",
                   dose_time=dose_time, window_minutes=window)
    source = "patient" if s.agent_role == "hasta" else ("family" if s.agent_role in ("bakim_veren", "aile") else "agent")
    lid = db.insert("medication_logs", {"patient_id": s.patient_id, "medication_id": m["id"], "scheduled_time": dose_time,
                                        "date": today, "taken_at": session.now_iso(), "source": source})
    return ok(log_id=lid, medication=m["name"], dose_time=dose_time, taken_at=session.now_iso())


@srv.tool(write=True)
def record_observation(kind: str, severity: int = 1, note: str | None = None) -> dict:
    """Gözlem kaydeder. kind: agitation/mood/sleep/appetite/repeat_question/wandering/other; severity 0-3."""
    s = session.current()
    kinds = ("agitation", "mood", "sleep", "appetite", "repeat_question", "wandering", "other")
    if kind not in kinds:
        return err("invalid", f"kind şunlardan biri olmalı: {', '.join(kinds)}")
    if not 0 <= severity <= 3:
        return err("invalid", "severity 0-3 arası olmalı")
    source = "family" if s.agent_role in ("bakim_veren", "aile") else "agent"
    oid = db.insert("observations", {"patient_id": s.patient_id, "ts": session.now_iso(), "kind": kind,
                                     "severity": severity, "note": note, "source": source})
    return ok(observation_id=oid)


if __name__ == "__main__":
    srv.run()
