"""konum: son konum, guvenli bolgeler, eve donus tarifi, cikis/donus olaylari (ortak veri: kaynak)."""
import math
import re
from datetime import datetime

from myosa.common import kaynak, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.rules.geo import bolge_icinde, en_yakin_bolge, ev_ile, haversine_m as _haversine_m

srv = RefakatServer("konum")
YONLER = ["kuzey", "kuzeydoğu", "doğu", "güneydoğu", "güney", "güneybatı", "batı", "kuzeybatı"]


def _bearing(lat1, lon1, lat2, lon2) -> float:
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def _yon(deg: float) -> str:
    return YONLER[int((deg + 22.5) // 45) % 8]


def _round_m(m: float) -> int:
    return int(round(m / 50.0) * 50) if m >= 100 else int(round(m / 10.0) * 10)


def _street(address: str | None) -> str | None:
    if not address:
        return None
    m = re.search(r"([^\s,.]+)\s+(Sok\.?|Sk\.?|Sokak|Cad\.?|Caddesi)", address)
    if not m:
        return None
    tur = {"sok": "Sokak", "sk": "Sokak", "sokak": "Sokak", "cad": "Caddesi", "caddesi": "Caddesi"}[m.group(2).rstrip(".").lower()]
    return f"{m.group(1)} {tur}"


def _ctx():
    ev = kaynak.ev()
    if ev["enlem"] is None:
        return None, None, session.now()
    return ev, ev_ile(kaynak.guvenli_bolgeler(), ev), session.now()


def _gun_konumlari(tarih: str | None, now: datetime) -> list[dict]:
    """Gunun konumlari (simdiden sonrakiler sayilmaz), zaman sirali."""
    simdi = now.isoformat(timespec="seconds")
    return [k for k in kaynak.konumlar(tarih) if k["zaman"] <= simdi]


def _son(now: datetime) -> dict | None:
    pts = _gun_konumlari(None, now)
    if pts:
        return pts[-1]
    s = kaynak.son_konum()
    return s if s and s["zaman"] <= now.isoformat(timespec="seconds") else None


def _icinde(bolgeler: list[dict], k: dict) -> dict | None:
    return bolge_icinde(bolgeler, k["enlem"], k["boylam"], k["zaman"][11:16])


@srv.tool()
def get_current_location() -> dict:
    """Hastanın son konumu ve evden uzaklığı (metre)."""
    ev, bl, now = _ctx()
    if not ev:
        return err("not_found", "Ev konumu tanımlı değil")
    loc = _son(now)
    if not loc:
        return err("insufficient_data", "Konum verisi yok")
    d = _haversine_m(loc["enlem"], loc["boylam"], ev["enlem"], ev["boylam"])
    b = _icinde(bl, loc)
    return ok(lat=loc["enlem"], lon=loc["boylam"], ts=loc["zaman"], label=loc["bilinen_yer"], evden_uzaklik_m=round(d),
              guvenli_bolgede=b is not None, bolge=b["ad"] if b else None)


@srv.tool()
def check_safe_zone() -> dict:
    """Güvenli bölgelerden birinde mi? Değilse ne kadar dışarıda ve kaç dakikadır."""
    ev, bl, now = _ctx()
    if not ev:
        return err("not_found", "Ev konumu tanımlı değil")
    pts = _gun_konumlari(None, now)
    loc = pts[-1] if pts else _son(now)
    if not loc:
        return err("insufficient_data", "Konum verisi yok")
    d = _haversine_m(loc["enlem"], loc["boylam"], ev["enlem"], ev["boylam"])
    b = _icinde(bl, loc)
    if b:
        return ok(guvenli_bolgede=True, evden_uzaklik_m=round(d), yaricap_m=b["yaricap_m"], bolge=b["ad"])
    yakin, kenar = en_yakin_bolge(bl, loc["enlem"], loc["boylam"], loc["zaman"][11:16])
    since = loc["zaman"]
    for k in reversed(pts):
        if _icinde(bl, k):
            break
        since = k["zaman"]
    mins = int((now - datetime.fromisoformat(since)).total_seconds() // 60)
    return ok(guvenli_bolgede=False, evden_uzaklik_m=round(d), yaricap_m=yakin["yaricap_m"] if yakin else None,
              disarida_m=round(kenar), disarida_dakika=mins, disari_cikis_ts=since,
              en_yakin_bolge=yakin["ad"] if yakin else None)


@srv.tool()
def get_route_home() -> dict:
    """Eve dönüş için kısa, sakin, adım adım tarif (pusula yönü + mesafe). 1 km'den uzaksa aileyi aramayı önerir."""
    ev, bl, now = _ctx()
    if not ev:
        return err("not_found", "Ev konumu tanımlı değil")
    loc = _son(now)
    if not loc:
        return err("insufficient_data", "Konum verisi yok")
    d = _haversine_m(loc["enlem"], loc["boylam"], ev["enlem"], ev["boylam"])
    yon = _yon(_bearing(loc["enlem"], loc["boylam"], ev["enlem"], ev["boylam"]))
    sokak = _street(ev["adres"])
    adres = ev["adres"]
    if d < 30:
        adimlar = ["Evin hemen yanındasın.", "Kapıya doğru yürüyebilirsin."]
    else:
        m = _round_m(d)
        adimlar = [f"Evin {yon} yönünde, yaklaşık {m} metre.", "Yavaşça yürü, acele etme."]
        if sokak:
            ek = "ne" if sokak.endswith("Caddesi") else "a"
            adimlar.append(f"{sokak}'{ek} dön, evin orada.")
        adimlar.append("Zorlanırsan durup dinlenebilirsin.")
    aile = d > 1000
    if aile:
        adimlar.append("Evden biraz uzaktasın. Ailenden birini arayalım, seninle birlikte olsunlar.")
    return ok(mesafe_m=round(d), yon=yon, adimlar=adimlar, metin=" ".join(adimlar), ev_adresi=adres,
              aileyi_ara=aile)


@srv.tool()
def get_location_events(date: str | None = None) -> dict:
    """Gün içinde güvenli bölgeden çıkış ve dönüş olayları."""
    ev, bl, now = _ctx()
    if not ev:
        return err("not_found", "Ev konumu tanımlı değil")
    d = (date or session.today())[:10]
    rows = _gun_konumlari(d, now)
    events, inside = [], True
    for t in rows:
        now_in = _icinde(bl, t) is not None
        dist = round(_haversine_m(t["enlem"], t["boylam"], ev["enlem"], ev["boylam"]))
        if inside and not now_in:
            events.append({"tur": "cikis", "ts": t["zaman"], "evden_uzaklik_m": dist})
        elif not inside and now_in:
            events.append({"tur": "donus", "ts": t["zaman"], "evden_uzaklik_m": dist})
        inside = now_in
    return ok(tarih=d, olaylar=events, su_an_disarida=not inside, konum_sayisi=len(rows))


if __name__ == "__main__":
    srv.run()
