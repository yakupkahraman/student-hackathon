"""rapor sunucusu: aile akşam raporu, haftalık eğilim, doktor özeti."""
from myosa.common import kaynak, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.mcp_servers.rapor import builder

srv = RefakatServer("rapor")


@srv.tool(write=True)
def create_daily_family_report(date: str | None = None) -> dict:
    """Ailenin akşam okuyacağı günlük raporu üretir ve kaydeder (date: YYYY-AA-GG, boşsa bugün). Aynı gün için tekrar çağrılırsa mevcut raporu döner."""
    try:
        r = builder.aksam_raporu_yaz(date)
    except ValueError:
        return err("invalid", f"date YYYY-AA-GG olmalı: {date}")
    return ok(report_id=r["rapor_id"], yeni=r["yeni"], rapor=r["icerik"])


@srv.tool()
def create_weekly_report() -> dict:
    """Son 7 günün eğilim raporunu (tekrar soru, huzursuzluk, hatırlama, uyku, nabız, ilaç) üretir; kaydedilmez."""
    return ok(report_id=None, rapor=builder.build_weekly(session.now()))


@srv.tool(write=True)
def create_doctor_summary(days: int = 14) -> dict:
    """Doktor ziyareti için gözleme dayalı, sade bir özet üretir ve kaydeder (days: gün sayısı, en çok 30)."""
    rid, rapor = builder.create_doctor(days)
    return ok(report_id=rid, rapor=rapor)


@srv.tool()
def get_report(report_id: str) -> dict:
    """Kayıtlı bir raporu id ile getirir."""
    r = builder.rapor_oku(report_id)
    if not r:
        return err("not_found", "Rapor bulunamadı")
    return ok(report_id=str(r["id"]), tur=r["tur"], donem=[kaynak.yerel(r["aralik_bas"]), kaynak.yerel(r["aralik_bit"])],
              olusturma=kaynak.yerel(r["olusturuldu"]), rapor=builder._json(r["icerik"], {}))


if __name__ == "__main__":
    srv.run()
