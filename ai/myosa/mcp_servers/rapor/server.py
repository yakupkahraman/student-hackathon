"""rapor sunucusu: aile akşam raporu, haftalık eğilim, doktor özeti."""
import json

from myosa.common import db, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.mcp_servers.rapor import builder

srv = RefakatServer("rapor")


@srv.tool(write=True)
def create_daily_family_report(date: str | None = None) -> dict:
    """Ailenin akşam okuyacağı günlük raporu üretir ve kaydeder (date: YYYY-AA-GG, boşsa bugün)."""
    rid, rapor = builder.create_daily_family(session.current().patient_id, session.now(), date)
    return ok(report_id=rid, rapor=rapor)


@srv.tool(write=True)
def create_weekly_report() -> dict:
    """Son 7 günün eğilim raporunu (tekrar soru, huzursuzluk, hatırlama, uyku, nabız, ilaç) üretir."""
    rid, rapor = builder.create_weekly(session.current().patient_id, session.now())
    return ok(report_id=rid, rapor=rapor)


@srv.tool(write=True)
def create_doctor_summary(days: int = 14) -> dict:
    """Doktor ziyareti için gözleme dayalı, teşhis içermeyen özet üretir (days: gün sayısı)."""
    rid, rapor = builder.create_doctor(session.current().patient_id, session.now(), days)
    return ok(report_id=rid, rapor=rapor)


@srv.tool()
def get_report(report_id: str) -> dict:
    """Kayıtlı bir raporu id ile getirir."""
    r = db.one("SELECT * FROM reports WHERE id=? AND patient_id=?", (report_id, session.current().patient_id))
    if not r:
        return err("not_found", "Rapor bulunamadı")
    return ok(report_id=r["id"], tur=r["kind"], donem=[r["period_start"], r["period_end"]],
              olusturma=r["created_at"], rapor=json.loads(r["content"]))


if __name__ == "__main__":
    srv.run()
