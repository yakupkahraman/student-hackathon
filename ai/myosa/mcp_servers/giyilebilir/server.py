"""giyilebilir: saat verisi (ai.vitals, ai.sleep_sessions). Salt okunur.

Veri simulasyondur (myosa/data/wearable_sim.py ve seed); donuslerde ``kaynak: "simulasyon"`` yazar.
"""
from datetime import date as date_, timedelta

from myosa.common import db, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.mcp_servers.analiz.metrics import resting_hr

srv = RefakatServer("giyilebilir")

KAYNAK = "simulasyon"


def _date(date):
    return (date or session.today())[:10]


def _gun_araligi(d: str) -> tuple[str, str]:
    return d, (date_.fromisoformat(d) + timedelta(days=1)).isoformat()


@srv.tool()
def get_heart_rate(minutes: int = 60) -> dict:
    """Son N dakikadaki nabız ölçümleri, ortalama ve kişisel dinlenme nabzına göre yükselme."""
    pid, now = session.current().patient_id, session.now()
    rows = db.query(
        "SELECT ts, heart_rate FROM vitals WHERE patient_id=? AND ts>? AND ts<=? AND heart_rate IS NOT NULL ORDER BY ts",
        (pid, (now - timedelta(minutes=minutes)).isoformat(timespec="seconds"), now.isoformat(timespec="seconds")))
    if not rows:
        return err("insufficient_data", "Bu aralıkta nabız ölçümü yok")
    avg = sum(r["heart_rate"] for r in rows) / len(rows)
    rest = resting_hr(pid, now)
    out = dict(olcumler=rows[-10:], olcum_sayisi=len(rows), ortalama=round(avg, 1),
               son=rows[-1]["heart_rate"], dinlenme_nabzi=rest, kaynak=KAYNAK)
    if rest is not None:
        el = round(avg - rest, 1)
        out["yukselme"] = el
        out["durum"] = "yuksek" if el >= 20 else "hafif_yuksek" if el >= 10 else "normal"
    return ok(**out)


def _gunluk(pid: str, d: str) -> list[dict]:
    bas, bit = _gun_araligi(d)
    return db.query("SELECT ts, heart_rate, steps FROM vitals WHERE patient_id=? AND ts>=? AND ts<? ORDER BY ts",
                    (pid, bas, bit))


@srv.tool()
def get_vitals_summary(date: str | None = None) -> dict:
    """Günlük nabız min/ortalama/maks ve toplam adım."""
    pid, d = session.current().patient_id, _date(date)
    rows = _gunluk(pid, d)
    hr = [r["heart_rate"] for r in rows if r["heart_rate"] is not None]
    st = [r["steps"] for r in rows if r["steps"] is not None]
    if not hr and not st:
        return err("insufficient_data", f"{d} için saat verisi yok")
    return ok(tarih=d, nabiz_min=min(hr) if hr else None, nabiz_ort=round(sum(hr) / len(hr), 1) if hr else None,
              nabiz_maks=max(hr) if hr else None, olcum_sayisi=len(hr), adim=sum(st), kaynak=KAYNAK)


@srv.tool()
def get_sleep(date: str | None = None) -> dict:
    """O gün için (önceki gece) uyku süresi ve uyanma sayısı."""
    pid, d = session.current().patient_id, _date(date)
    rows = db.query("SELECT minutes, awakenings FROM sleep_sessions WHERE patient_id=? AND date=?", (pid, d))
    dk = [r["minutes"] for r in rows if r["minutes"] is not None]
    if not dk:
        return err("insufficient_data", f"{d} için uyku kaydı yok")
    toplam = sum(dk)
    return ok(tarih=d, uyku_dk=toplam, uyku_saat=round(toplam / 60, 1),
              uyanma=sum(r["awakenings"] or 0 for r in rows), kaynak=KAYNAK)


@srv.tool()
def get_activity(date: str | None = None) -> dict:
    """Saatlik adım sayıları ve toplam."""
    pid, d = session.current().patient_id, _date(date)
    rows = [r for r in _gunluk(pid, d) if r["steps"] is not None]
    if not rows:
        return err("insufficient_data", f"{d} için adım verisi yok")
    hours: dict[int, int] = {}
    for r in rows:
        h = int(r["ts"][11:13])
        hours[h] = hours.get(h, 0) + r["steps"]
    return ok(tarih=d, saatlik=[{"saat": h, "adim": hours[h]} for h in sorted(hours)], toplam=sum(hours.values()),
              kaynak=KAYNAK)


if __name__ == "__main__":
    srv.run()
