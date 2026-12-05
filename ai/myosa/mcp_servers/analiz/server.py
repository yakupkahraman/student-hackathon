"""analiz: salt okunur. Hesaplar metrics.py'de."""
from myosa.common import session
from myosa.common.errors import ok
from myosa.common.server_base import RefakatServer
from myosa.mcp_servers.analiz import metrics

srv = RefakatServer("analiz")


def _ctx():
    return session.current().patient_id, session.now()


@srv.tool()
def get_baseline(days: int = 21) -> dict:
    """Son N günün günlük ortalamaları (huzursuzluk, tekrar eden soru, nabız, adım, uyku). 7 günden az veri varsa genel varsayım."""
    pid, now = _ctx()
    return ok(**metrics.get_baseline(pid, now, days))


@srv.tool()
def get_hourly_pattern(days: int = 21) -> dict:
    """Saat başına huzursuzluk/tekrar eden soru sıklığı (0-23)."""
    pid, now = _ctx()
    return ok(**metrics.hourly_pattern(pid, now, days))


@srv.tool()
def get_risk_window() -> dict:
    """Akşam huzursuzluk (risk) penceresi: baslangic, bitis, kaynak, guven. Veri azsa (7 günden az) hasta kaydındaki gün batımı penceresi, varsayılan 16:00-20:00."""
    pid, now = _ctx()
    return ok(**metrics.risk_window(pid, now))


@srv.tool()
def detect_changes() -> dict:
    """Bugünü kişisel normalle kıyaslar; belirgin sapmaları (alan, bugun, normal, yorum) listeler."""
    pid, now = _ctx()
    return ok(**metrics.detect_changes(pid, now))


@srv.tool()
def get_good_window() -> dict:
    """Hatırlatma/etkinlik için en uygun saatler (cevap oranı x sakinlik)."""
    pid, now = _ctx()
    return ok(**metrics.good_window(pid, now))


@srv.tool()
def get_daily_cognition(date: str | None = None) -> dict:
    """Günlük hafıza göstergesi: hatırlama oranı, tekrar eden soru, 7 günlük ortalamayla kıyas."""
    pid, now = _ctx()
    return ok(**metrics.daily_cognition(pid, now, date))


@srv.tool()
def get_current_risk() -> dict:
    """Şu anki risk (0-1) ve Türkçe gerekçeler: risk penceresi, bugünkü sapmalar, son saat nabzı."""
    pid, now = _ctx()
    return ok(**metrics.current_risk(pid, now))


if __name__ == "__main__":
    srv.run()
