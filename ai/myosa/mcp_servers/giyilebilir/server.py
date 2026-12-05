"""giyilebilir: saat verisi (vitals, sleep_sessions). Salt okunur."""
from myosa.common import db, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.mcp_servers.analiz.metrics import resting_hr

srv = RefakatServer("giyilebilir")


def _date(date):
    return date or session.today()


@srv.tool()
def get_heart_rate(minutes: int = 60) -> dict:
    """Son N dakikadaki nabız ölçümleri, ortalama ve kişisel dinlenme nabzına göre yükselme."""
    pid, now = session.current().patient_id, session.now()
    from datetime import timedelta
    rows = db.query(
        "SELECT ts, heart_rate FROM vitals WHERE patient_id=? AND ts>? AND ts<=? AND heart_rate IS NOT NULL ORDER BY ts",
        (pid, (now - timedelta(minutes=minutes)).isoformat(timespec="seconds"), now.isoformat(timespec="seconds")))
    if not rows:
        return err("insufficient_data", "Bu aralıkta nabız ölçümü yok")
    avg = sum(r["heart_rate"] for r in rows) / len(rows)
    rest = resting_hr(pid, now)
    out = dict(olcumler=rows[-10:], olcum_sayisi=len(rows), ortalama=round(avg, 1),
               son=rows[-1]["heart_rate"], dinlenme_nabzi=rest)
    if rest is not None:
        el = round(avg - rest, 1)
        out["yukselme"] = el
        out["durum"] = "yuksek" if el >= 20 else "hafif_yuksek" if el >= 10 else "normal"
    return ok(**out)


@srv.tool()
def get_vitals_summary(date: str | None = None) -> dict:
    """Günlük nabız min/ortalama/maks ve toplam adım."""
    pid, d = session.current().patient_id, _date(date)
    r = db.one("SELECT MIN(heart_rate) mn, AVG(heart_rate) av, MAX(heart_rate) mx, COUNT(heart_rate) n, SUM(steps) st "
               "FROM vitals WHERE patient_id=? AND ts>=? AND ts<?", (pid, d, d + "~"))
    if not r or not r["n"] and r["st"] is None:
        return err("insufficient_data", f"{d} için saat verisi yok")
    return ok(tarih=d, nabiz_min=r["mn"], nabiz_ort=round(r["av"], 1) if r["av"] is not None else None,
              nabiz_maks=r["mx"], olcum_sayisi=r["n"], adim=r["st"] or 0)


@srv.tool()
def get_sleep(date: str | None = None) -> dict:
    """O gün için (önceki gece) uyku süresi ve uyanma sayısı."""
    pid, d = session.current().patient_id, _date(date)
    r = db.one("SELECT SUM(minutes) m, SUM(awakenings) a FROM sleep_sessions WHERE patient_id=? AND date=?", (pid, d))
    if not r or r["m"] is None:
        return err("insufficient_data", f"{d} için uyku kaydı yok")
    return ok(tarih=d, uyku_dk=r["m"], uyku_saat=round(r["m"] / 60, 1), uyanma=r["a"] or 0)


@srv.tool()
def get_activity(date: str | None = None) -> dict:
    """Saatlik adım sayıları ve toplam."""
    pid, d = session.current().patient_id, _date(date)
    rows = db.query("SELECT ts, steps FROM vitals WHERE patient_id=? AND ts>=? AND ts<? AND steps IS NOT NULL",
                    (pid, d, d + "~"))
    if not rows:
        return err("insufficient_data", f"{d} için adım verisi yok")
    hours: dict[int, int] = {}
    for r in rows:
        h = int(r["ts"][11:13])
        hours[h] = hours.get(h, 0) + r["steps"]
    return ok(tarih=d, saatlik=[{"saat": h, "adim": hours[h]} for h in sorted(hours)], toplam=sum(hours.values()))


if __name__ == "__main__":
    srv.run()
