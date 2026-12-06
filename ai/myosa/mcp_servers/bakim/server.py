"""bakim: ilac (yalnizca saat + etiket), rutin, takvim ve gozlem kayitlari.

Ilac adi ve doz bilgisi yoktur; hicbir cikti bunlari gostermez.
"""
import re
import unicodedata
from datetime import datetime, timedelta

from myosa.common import db, kaynak, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer

srv = RefakatServer("bakim")

PENCERE_DK = 180          # saat verilmediginde "simdiki doz" icin +-pencere
VARSAYILAN_SURE_DK = 30
_SAAT_RE = re.compile(r"(?<!\d)([01]?\d|2[0-3])[:.]([0-5]\d)(?!\d)")


def _fold(s: str) -> str:
    s = (s or "").replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


def _at(date: str, hhmm: str) -> datetime:
    return datetime.fromisoformat(f"{date}T{hhmm}:00")


def _rutin_ayristir(metin: str) -> dict:
    """Serbest metin rutini ('Sabah 08:30 kahvalti, ...') -> {title, time|None}. Ilk saat kullanilir."""
    m = _SAAT_RE.search(metin)
    return {"title": metin, "time": f"{int(m.group(1)):02d}:{m.group(2)}" if m else None}


def _doz_eslesir(d: dict, ifade: str | None) -> bool:
    q = _fold(ifade or "")
    return not q or q in _fold(d["etiket"])


def _dozlar(ifade: str | None = None) -> list[dict]:
    out = []
    for d in kaynak.ilac_durumu():
        if not _doz_eslesir(d, ifade):
            continue
        out.append({"ilac_saati_id": d["ilac_saati_id"], "name": d["etiket"], "etiket": d["etiket"], "time": d["saat"],
                    "taken": bool(d["alindi"]), "taken_at": d["zaman"]})
    return sorted(out, key=lambda d: d["time"])


def _takvim_ogeleri() -> list[dict]:
    out = []
    for t in kaynak.bugunku_takvim():
        out.append({"title": t["baslik"], "time": (t["baslangic"] or "")[11:16] or None,
                    "ends_at": (t.get("bitis") or "")[11:16] or None, "place": t.get("yer_adi")})
    return out


@srv.tool()
def get_today_schedule() -> dict:
    """Bugünün ilaç saatlerini (alındı/alınmadı), rutinlerini ve takvimini saat sırasıyla verir."""
    items = [{"type": "medication", "time": d["time"], "title": d["etiket"], "taken": d["taken"],
              "taken_at": d["taken_at"]} for d in _dozlar()]
    for t in _takvim_ogeleri():
        items.append({"type": "calendar", "time": t["time"], "title": t["title"], "kind": "takvim",
                      "ends_at": t["ends_at"], "place": t["place"]})
    for metin in kaynak.rutin():
        r = _rutin_ayristir(metin)
        items.append({"type": "routine", "time": r["time"], "title": r["title"], "kind": "rutin"})
    items.sort(key=lambda i: (i["time"] or "99:99", i["type"]))
    return ok(date=session.today(), items=items)


def _soru_gibi(metin: str) -> bool:
    """Konusma yaziya dokulurken soru isareti dusebilir; son sozcuk soru eki mi diye de bakilir."""
    if "?" in metin:
        return True
    sozler = metin.lower().split()
    return bool(sozler) and re.fullmatch(r"m[ıiuü]\w*", sozler[-1].strip(".,!")) is not None


@srv.tool()
def get_current_activity() -> dict:
    """Şu an yapılması gerekeni ve sıradakini verir; son söylenen eylemi de ekler ("Ne yapıyordum?")."""
    now, today = session.now(), session.today()
    adaylar = []
    for t in _takvim_ogeleri():
        if t["time"]:
            adaylar.append({"title": t["title"], "time": t["time"], "kind": "takvim", "bitis": t["ends_at"]})
    for metin in kaynak.rutin():
        r = _rutin_ayristir(metin)
        if r["time"]:
            adaylar.append({"title": r["title"], "time": r["time"], "kind": "rutin", "bitis": None})
    adaylar.sort(key=lambda a: a["time"])
    current = nxt = None
    for a in adaylar:
        start = _at(today, a["time"])
        end = _at(today, a["bitis"]) if a["bitis"] else start + timedelta(minutes=VARSAYILAN_SURE_DK)
        if end <= start:
            end = start + timedelta(minutes=VARSAYILAN_SURE_DK)
        if start <= now < end and current is None:
            current = {"title": a["title"], "time": a["time"], "kind": a["kind"], "ends_at": end.strftime("%H:%M")}
        elif start > now and nxt is None:
            nxt = {"title": a["title"], "time": a["time"], "kind": a["kind"]}
    # Hastanin kendi sozu de verilir: Myosa olgu degil beyan dili kullanir ("...soylemistin").
    # Kural tabanli eylem ozeti yalniz gecmis zamani yakalar; "eczaneye gidecegim" gibi planlar
    # ozetsiz kalabildigi icin eylemli kayit yoksa soru olmayan, "tamam"dan uzun son soz kullanilir.
    kayitlar = list(reversed(kaynak.bugunku_kayitlar()))
    secilen = next((k for k in kayitlar if (k.get("yapilandirilmis") or {}).get("eylem")), None) or next(
        (k for k in kayitlar if len((k.get("transkript") or "").split()) >= 3 and not _soru_gibi(k["transkript"])), None)
    son_eylem = None
    if secilen:
        son_eylem = {"eylem": (secilen.get("yapilandirilmis") or {}).get("eylem"),
                     "soz": (secilen.get("transkript") or "").strip() or None,
                     "zaman": (secilen["zaman"] or "")[11:16]}
    return ok(now=now.strftime("%H:%M"), current=current, next=nxt, son_eylem=son_eylem)


@srv.tool()
def get_medication_status(name: str | None = None) -> dict:
    """"İlacımı içtim mi?": bugünkü her ilaç saati için etiket, saat ve alındı mı. name: etiket ya da sabah/akşam gibi ifade (isteğe bağlı)."""
    doses = _dozlar(name)
    if name and not doses:
        return err("not_found", "Bu ifadeyle eşleşen bir ilaç saati bulunamadı")
    return ok(doses=doses, all_taken=all(d["taken"] for d in doses) if doses else True)


def _doz_sec(medication_name: str | None, dose_time: str | None) -> tuple[dict | None, dict | None]:
    """(doz, hata). Ad/etiket eslesmezse filtre uygulanmaz (hasta ilac adini soylemis olabilir)."""
    saatler = kaynak.ilac_saatleri()
    if not saatler:
        return None, err("not_found", "Tanımlı ilaç saati yok")
    adaylar = [s for s in saatler if _doz_eslesir({"etiket": s["etiket"]}, medication_name)] or saatler
    if dose_time and dose_time.strip():
        dt = dose_time.strip()
        m = _SAAT_RE.fullmatch(dt)
        if m:
            hhmm = f"{int(m.group(1)):02d}:{m.group(2)}"
            sec = [s for s in saatler if s["saat"] == hhmm]
        else:
            sec = [s for s in saatler if _doz_eslesir({"etiket": s["etiket"]}, dt)]
        if len(sec) == 1:
            return sec[0], None
        if len(sec) > 1:
            return None, err("ambiguous", "birden çok ilaç saati eşleşti", candidates=[s["etiket"] for s in sec])
        return None, err("invalid", f"{dt} saatinde ilaç saati yok", saatler=[s["saat"] for s in saatler])
    now, today = session.now(), session.today()
    yakin = [(abs((now - _at(today, s["saat"])).total_seconds()), s) for s in adaylar]
    yakin = [(f, s) for f, s in yakin if f <= PENCERE_DK * 60]
    if not yakin:
        return None, err("invalid", "Şu an bir ilaç saatine yakın değil", saatler=[s["saat"] for s in saatler],
                         window_minutes=PENCERE_DK)
    return min(yakin, key=lambda x: x[0])[1], None


@srv.tool(write=True)
def log_medication_taken(medication_name: str | None = None, dose_time: str | None = None) -> dict:
    """"İçtim" bildirimini kaydeder. medication_name: etiket ya da sabah/akşam gibi ifade; dose_time 'HH:MM'. İkisi de yoksa şu ana en yakın doz seçilir. Bugün içilmişse already_taken."""
    doz, hata = _doz_sec(medication_name, dose_time)
    if hata:
        return hata
    r = kaynak.ilac_alindi(doz["id"], "hasta_beyan")
    durum, zaman = r.get("durum"), r.get("zaman")
    if durum == "kaydedildi":
        return ok(medication=doz["etiket"], dose_time=doz["saat"], taken_at=zaman)
    if durum == "zaten_alindi":
        saat = (zaman or "")[11:16]
        return err("already_taken", f"Bugün zaten içilmiş (saat {saat}), tekrar içmene gerek yok.",
                   taken_at=zaman, dose_time=doz["saat"], medication=doz["etiket"])
    if durum == "jwt_yok":
        return err("insufficient_data", "Kaydedemedim, ilaç ekranındaki 'İçtim' düğmesine basabilirsin.",
                   durum="jwt_yok", dose_time=doz["saat"], medication=doz["etiket"])
    return err("not_found", "İlaç saati bulunamadı", durum=durum)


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
