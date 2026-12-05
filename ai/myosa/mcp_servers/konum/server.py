"""konum: son konum, guvenli bolge, eve donus tarifi, cikis/donus olaylari."""
import math
import re
from datetime import datetime

from myosa.common import db, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer

srv = RefakatServer("konum")
YONLER = ["kuzey", "kuzeydoğu", "doğu", "güneydoğu", "güney", "güneybatı", "batı", "kuzeybatı"]


def _haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _bearing(lat1, lon1, lat2, lon2) -> float:
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def _yon(deg: float) -> str:
    return YONLER[int((deg + 22.5) // 45) % 8]


def _home(pid):
    p = db.one("SELECT home_lat, home_lon, home_address, safe_radius_m FROM patients WHERE id=?", (pid,))
    if not p or p["home_lat"] is None:
        return None
    p["safe_radius_m"] = p["safe_radius_m"] or 300
    return p


def _latest(pid, now):
    return db.one("SELECT ts, lat, lon, label FROM locations WHERE patient_id=? AND ts<=? ORDER BY ts DESC LIMIT 1",
                  (pid, now.isoformat(timespec="seconds")))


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
    pid = session.current().patient_id
    h = _home(pid)
    return pid, h, session.now()


@srv.tool()
def get_current_location() -> dict:
    """Hastanın son konumu ve evden uzaklığı (metre)."""
    pid, h, now = _ctx()
    if not h:
        return err("not_found", "Ev konumu tanımlı değil")
    loc = _latest(pid, now)
    if not loc:
        return err("insufficient_data", "Konum verisi yok")
    d = _haversine_m(loc["lat"], loc["lon"], h["home_lat"], h["home_lon"])
    return ok(lat=loc["lat"], lon=loc["lon"], ts=loc["ts"], label=loc["label"], evden_uzaklik_m=round(d),
              guvenli_bolgede=d <= h["safe_radius_m"])


@srv.tool()
def check_safe_zone() -> dict:
    """Güvenli bölgede mi? Değilse ne kadar dışarıda ve kaç dakikadır."""
    pid, h, now = _ctx()
    if not h:
        return err("not_found", "Ev konumu tanımlı değil")
    loc = _latest(pid, now)
    if not loc:
        return err("insufficient_data", "Konum verisi yok")
    r = h["safe_radius_m"]
    d = _haversine_m(loc["lat"], loc["lon"], h["home_lat"], h["home_lon"])
    if d <= r:
        return ok(guvenli_bolgede=True, evden_uzaklik_m=round(d), yaricap_m=r)
    track = db.query("SELECT ts, lat, lon FROM locations WHERE patient_id=? AND ts<=? ORDER BY ts DESC LIMIT 500",
                     (pid, now.isoformat(timespec="seconds")))
    since = track[0]["ts"]
    for t in track:
        if _haversine_m(t["lat"], t["lon"], h["home_lat"], h["home_lon"]) <= r:
            break
        since = t["ts"]
    mins = int((now - datetime.fromisoformat(since)).total_seconds() // 60)
    return ok(guvenli_bolgede=False, evden_uzaklik_m=round(d), yaricap_m=r, disarida_m=round(d - r),
              disarida_dakika=mins, disari_cikis_ts=since)


@srv.tool()
def get_route_home() -> dict:
    """Eve dönüş için kısa, sakin, adım adım tarif (pusula yönü + mesafe). 1 km'den uzaksa aileyi aramayı önerir."""
    pid, h, now = _ctx()
    if not h:
        return err("not_found", "Ev konumu tanımlı değil")
    loc = _latest(pid, now)
    if not loc:
        return err("insufficient_data", "Konum verisi yok")
    d = _haversine_m(loc["lat"], loc["lon"], h["home_lat"], h["home_lon"])
    yon = _yon(_bearing(loc["lat"], loc["lon"], h["home_lat"], h["home_lon"]))
    sokak = _street(h["home_address"])
    adres = h["home_address"]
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
    pid, h, now = _ctx()
    if not h:
        return err("not_found", "Ev konumu tanımlı değil")
    d = date or session.today()
    rows = db.query("SELECT ts, lat, lon FROM locations WHERE patient_id=? AND ts>=? AND ts<? AND ts<=? ORDER BY ts",
                    (pid, d, d + "~", now.isoformat(timespec="seconds")))
    r = h["safe_radius_m"]
    events, inside = [], True
    for t in rows:
        dist = _haversine_m(t["lat"], t["lon"], h["home_lat"], h["home_lon"])
        now_in = dist <= r
        if inside and not now_in:
            events.append({"tur": "cikis", "ts": t["ts"], "evden_uzaklik_m": round(dist)})
        elif not inside and now_in:
            events.append({"tur": "donus", "ts": t["ts"], "evden_uzaklik_m": round(dist)})
        inside = now_in
    return ok(tarih=d, olaylar=events, su_an_disarida=not inside, konum_sayisi=len(rows))


if __name__ == "__main__":
    srv.run()
