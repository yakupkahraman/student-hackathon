"""Ortak verinin (public tablolar) TEK erisim noktasi.

MCP sunuculari ve servis, hasta/ilac/konum/bildirim/rapor/takvim verisine yalnizca buradan erisir.
Hasta kimligi her zaman ``session.current().patient_id``'dir (tek istisna: ``hasta_bul``).
SQL her iki arka uçta calisir (``?`` yer tutucu, ISO metin tarih, sqlite'a ozgu fonksiyon yok).

Zaman kurali: okunan tum zaman alanlari ``yerel()`` ile hastanin yerel saatine (Europe/Istanbul)
cevrilmis NAIVE ISO metindir ('2026-12-05T16:45:00'). Zaman damgasi veren kolonlar
(olusturuldu, zaman) Supabase'de DB varsayilani (now()) ile yazilir; demo saati
(demo_saat_farki) kural motorunda bu sekilde hesaplanir. SQLite'ta ``session.now_iso()`` yazilir.

Fonksiyonlar ozeti (hepsi oturum hastasi icin):
  hasta_bul(user_id, rol) -> hasta_id | None
  hasta() -> dict | None ; ad() ; takma_ad()
  aile() ; vefat_edenler() ; rutin() ; sakinlestirenler() ; tetikleyiciler()
  refakatciler() -> [{ad, telefon, sira, user_id}]
  ilac_saatleri() -> [{id, saat, etiket}] ; ilac_kayitlari(tarih=None) -> [{...}]
  ilac_durumu(tarih=None) -> [{ilac_saati_id, saat, etiket, alindi, zaman}]
  ilac_alindi(ilac_saati_id, kaynak='hasta_beyan') -> {durum: kaydedildi|zaten_alindi|jwt_yok|bulunamadi, zaman?}
  acil_baslat(kanit) -> {olay_id, yeni}
  son_konum() ; konumlar(tarih=None) ; guvenli_bolgeler() ; ev() ; bugunku_takvim()
  bildirim_yaz(seviye, sinyal, baslik, metin, kanit=None) -> {yazildi, id}
  cikti_yaz(tur, metin, ses_yolu=None) -> id
  kayit_yaz(transkript, yapilandirilmis) -> id ; bugunku_kayitlar()
  bekleyen_mesajlar(simdi) ; mesaj_iletildi(mesaj_id, zaman) -> bool
  rapor_var(tur, tarih) -> bool ; rapor_yaz(tur, aralik_bas, aralik_bit, icerik) -> id ; gunluk_ozet_yaz(tarih, ozet)
  bildirim_sayilari(tarih) -> {sari, turuncu, kirmizi}
"""
import json
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from . import config, db, session, supabase

CIKTI_TURLERI = ("sohbet_daveti", "refakatci_mesaji", "hatirlatma", "sakinlestirme", "yol_tarifi", "iyi_misin")
ILAC_KAYNAKLARI = ("hasta_beyan", "hasta_buton", "refakatci")
AI_SEVIYELERI = ("sari", "turuncu")


# --- yardimcilar ------------------------------------------------------------------

def yerel(ts: Any) -> Any:
    """'+03:00' / 'Z' gibi ofsetli zamani Istanbul yerel NAIVE ISO'ya cevirir; naive olani aynen birakir."""
    if ts is None:
        return None
    if isinstance(ts, datetime):
        dt = ts
    elif isinstance(ts, str):
        t = ts.strip()
        try:
            dt = datetime.fromisoformat(t[:-1] + "+00:00" if t.endswith("Z") else t)
        except ValueError:
            return ts
        if dt.tzinfo is None:
            return ts
    else:
        return ts
    if dt.tzinfo is not None:
        dt = dt.astimezone(ZoneInfo(config.HASTA_SAAT_DILIMI)).replace(tzinfo=None)
    return dt.isoformat(timespec="seconds")


def _hm(v: Any) -> Any:
    """'09:00:00' -> '09:00'."""
    return v[:5] if isinstance(v, str) and len(v) >= 5 else v


def _json(v: Any, varsayilan: Any) -> Any:
    if v is None or v == "":
        return varsayilan
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return varsayilan
    return v


def _hid() -> str:
    return session.current().patient_id


def _iso(v: Any) -> str:
    if isinstance(v, datetime):
        return v.isoformat(timespec="seconds")
    return str(v)


def _gun(tarih: str | date | None) -> tuple[str, str]:
    """Gunun yerel [baslangic, ertesi gun) siniri (ISO)."""
    d = date.fromisoformat(str(tarih)[:10]) if tarih else date.fromisoformat(session.today())
    return f"{d.isoformat()}T00:00:00", f"{(d + timedelta(days=1)).isoformat()}T00:00:00"


def _zaman_alani(row: dict, kolon: str) -> dict:
    """SQLite'ta zaman damgasini biz yazariz; Supabase'de DB varsayilani (now()) kalir."""
    if config.backend() == "sqlite":
        row[kolon] = session.now_iso()
    return row


def _bayrak(v: Any) -> bool | None:
    return None if v is None else bool(v)


# --- hasta ve profil ----------------------------------------------------------------

def hasta_bul(user_id: str, rol: str) -> str | None:
    """Kullanicinin hasta kimligi: hasta icin kendisi, refakatci icin onayli ilk baglanti (sira'ya gore)."""
    if rol == "hasta":
        r = db.one("SELECT id FROM hastalar WHERE user_id=?", (user_id,))
        return str(r["id"]) if r else None
    if rol == "refakatci":
        r = db.one("SELECT hasta_id FROM baglantilar WHERE refakatci_id=? AND hasta_onayi AND refakatci_onayi "
                   "ORDER BY sira LIMIT 1", (user_id,))
        return str(r["hasta_id"]) if r else None
    return None


def hasta() -> dict | None:
    r = db.one("SELECT * FROM hastalar WHERE id=?", (_hid(),))
    if r is None:
        return None
    r["profil"] = _json(r.get("profil"), {})
    for k in ("sessiz_saat_bas", "sessiz_saat_bit", "gun_batimi_bas", "gun_batimi_bit"):
        r[k] = _hm(r.get(k))
    return r


def _profil() -> dict:
    h = hasta()
    return (h or {}).get("profil") or {}


def ad() -> str:
    h = hasta()
    return (h["gercek_ad"].split() or [""])[0] if h else ""


def takma_ad() -> str:
    h = hasta()
    return h["takma_ad"] if h else ""


def aile() -> list[dict]:
    return list(_profil().get("aile") or [])


def vefat_edenler() -> list[dict]:
    return list(_profil().get("vefat_eden_yakinlar") or [])


def rutin() -> list[str]:
    return list(_profil().get("rutin") or [])


def sakinlestirenler() -> list[str]:
    return list(_profil().get("sakinlestirenler") or [])


def tetikleyiciler() -> list[str]:
    return list(_profil().get("tetikleyiciler") or [])


def refakatciler() -> list[dict]:
    rows = db.query(
        "SELECT p.ad AS ad, p.telefon AS telefon, b.sira AS sira, b.refakatci_id AS user_id "
        "FROM baglantilar b JOIN profiller p ON p.user_id = b.refakatci_id "
        "WHERE b.hasta_id=? AND b.hasta_onayi AND b.refakatci_onayi ORDER BY b.sira", (_hid(),))
    return [{"ad": r["ad"], "telefon": r["telefon"], "sira": int(r["sira"]), "user_id": str(r["user_id"])} for r in rows]


# --- ilac ------------------------------------------------------------------------------

def ilac_saatleri() -> list[dict]:
    rows = db.query("SELECT id, saat, etiket FROM ilac_saatleri WHERE hasta_id=? ORDER BY saat", (_hid(),))
    return [{"id": str(r["id"]), "saat": _hm(r["saat"]), "etiket": r["etiket"]} for r in rows]


def ilac_kayitlari(tarih: str | None = None) -> list[dict]:
    t = (str(tarih)[:10] if tarih else session.today())
    rows = db.query("SELECT id, ilac_saati_id, tarih, alindi_zamani, kaynak FROM ilac_kayitlari "
                    "WHERE hasta_id=? AND tarih=? ORDER BY alindi_zamani", (_hid(), t))
    return [{"id": str(r["id"]), "ilac_saati_id": str(r["ilac_saati_id"]), "tarih": str(r["tarih"])[:10],
             "alindi_zamani": yerel(r["alindi_zamani"]), "kaynak": r["kaynak"]} for r in rows]


def ilac_durumu(tarih: str | None = None) -> list[dict]:
    kayit = {k["ilac_saati_id"]: k for k in ilac_kayitlari(tarih)}
    out = []
    for s in ilac_saatleri():
        k = kayit.get(s["id"])
        out.append({"ilac_saati_id": s["id"], "saat": s["saat"], "etiket": s["etiket"], "alindi": k is not None,
                    "zaman": k["alindi_zamani"][11:16] if k else None})
    return out


def ilac_alindi(ilac_saati_id: str, kaynak: str = "hasta_beyan") -> dict:
    """Dozu 'alindi' isaretler. Cift doz engeli veritabaninda (unique ilac_saati_id + tarih).

    Doner: {"durum": "kaydedildi"|"zaten_alindi", "zaman": ISO} | {"durum": "jwt_yok"} | {"durum": "bulunamadi"}.
    Supabase'de kullanici JWT'siyle public.ilac_alindi RPC'si cagrilir; JWT yoksa dogrudan yazilmaz.
    """
    if kaynak not in ILAC_KAYNAKLARI:
        raise ValueError(f"gecersiz kaynak: {kaynak}")
    if not db.one("SELECT id FROM ilac_saatleri WHERE id=? AND hasta_id=?", (ilac_saati_id, _hid())):
        return {"durum": "bulunamadi"}
    if config.backend() == "supabase":
        jwt = session.user_jwt()
        if not jwt:
            return {"durum": "jwt_yok"}
        r = supabase.rpc("ilac_alindi", {"ilac_saati_id": ilac_saati_id, "kaynak": kaynak}, jwt) or {}
        return {"durum": r.get("durum"), "zaman": yerel(r.get("zaman"))}
    n = db.execute(
        "INSERT INTO ilac_kayitlari (id, hasta_id, ilac_saati_id, tarih, alindi_zamani, kaynak) VALUES (?,?,?,?,?,?) "
        "ON CONFLICT (ilac_saati_id, tarih) DO NOTHING",
        (db.new_id(), _hid(), ilac_saati_id, session.today(), session.now_iso(), kaynak))
    if n == 0:
        r = db.one("SELECT alindi_zamani FROM ilac_kayitlari WHERE ilac_saati_id=? AND tarih=?",
                   (ilac_saati_id, session.today()))
        return {"durum": "zaten_alindi", "zaman": yerel(r["alindi_zamani"]) if r else None}
    return {"durum": "kaydedildi", "zaman": session.now_iso()}


# --- acil ----------------------------------------------------------------------------------

def acil_baslat(kanit: dict) -> dict:
    """Acil zincirini baslatir (tetikleyici 'ai'). Acik olay varsa yenisini acmaz. Doner {olay_id, yeni}."""
    hid = _hid()
    if config.backend() == "supabase":
        r = supabase.rpc("acil_durum_baslat", {"tetikleyici": "ai", "kanit": kanit or {}, "p_hasta_id": hid})
        return {"olay_id": str(r["olay_id"]), "yeni": bool(r["yeni"])}
    acik = db.one("SELECT id FROM acil_olaylari WHERE hasta_id=? AND adim <> 'kapandi' LIMIT 1", (hid,))
    if acik:
        return {"olay_id": acik["id"], "yeni": False}
    oid = db.insert("acil_olaylari", {"hasta_id": hid, "tetikleyici": "ai", "adim": "refakatci_1",
                                      "adim_zamani": session.now_iso(), "kanit": kanit or {}})
    return {"olay_id": oid, "yeni": True}


# --- konum ve takvim -----------------------------------------------------------------------

def _konum(r: dict) -> dict:
    return {"id": str(r["id"]), "zaman": yerel(r["zaman"]), "enlem": r["enlem"], "boylam": r["boylam"],
            "dogruluk_m": r.get("dogruluk_m"), "bilinen_yer": r.get("bilinen_yer"), "bolge_ici": _bayrak(r.get("bolge_ici"))}


def son_konum() -> dict | None:
    r = db.one("SELECT * FROM konumlar WHERE hasta_id=? ORDER BY zaman DESC LIMIT 1", (_hid(),))
    return _konum(r) if r else None


def konumlar(tarih: str | None = None) -> list[dict]:
    bas, bit = _gun(tarih)
    rows = db.query("SELECT * FROM konumlar WHERE hasta_id=? AND zaman >= ? AND zaman < ? ORDER BY zaman",
                    (_hid(), bas, bit))
    return [_konum(r) for r in rows]


def guvenli_bolgeler() -> list[dict]:
    rows = db.query("SELECT * FROM guvenli_bolgeler WHERE hasta_id=? ORDER BY ad", (_hid(),))
    return [{"id": str(r["id"]), "ad": r["ad"], "enlem": r["enlem"], "boylam": r["boylam"],
             "yaricap_m": r["yaricap_m"], "izinli_bas": _hm(r.get("izinli_bas")), "izinli_bit": _hm(r.get("izinli_bit"))}
            for r in rows]


def ev() -> dict:
    """{enlem, boylam, adres, yaricap_m}. Yaricap: adi 'Ev' olan guvenli bolge, yoksa 300."""
    h = hasta() or {}
    yaricap = 300
    for b in guvenli_bolgeler():
        if (b["ad"] or "").strip().lower() == "ev":
            yaricap = b["yaricap_m"]
            break
    return {"enlem": h.get("ev_enlem"), "boylam": h.get("ev_boylam"), "adres": h.get("adres_metni"), "yaricap_m": yaricap}


def bugunku_takvim() -> list[dict]:
    bas, bit = _gun(None)
    rows = db.query("SELECT id, baslik, baslangic, bitis, yer_adi FROM takvim "
                    "WHERE hasta_id=? AND NOT silindi AND baslangic >= ? AND baslangic < ? ORDER BY baslangic",
                    (_hid(), bas, bit))
    return [{"id": str(r["id"]), "baslik": r["baslik"], "baslangic": yerel(r["baslangic"]),
             "bitis": yerel(r.get("bitis")), "yer_adi": r.get("yer_adi")} for r in rows]


# --- bildirim ve cikti -----------------------------------------------------------------------

def _kanit_kapsar(buyuk: Any, kucuk: Any) -> bool:
    """jsonb '@>' benzeri: kucuk, buyuk'un alt kumesi mi."""
    if isinstance(kucuk, dict):
        return isinstance(buyuk, dict) and all(k in buyuk and _kanit_kapsar(buyuk[k], v) for k, v in kucuk.items())
    if isinstance(kucuk, list):
        return isinstance(buyuk, list) and all(any(_kanit_kapsar(b, x) for b in buyuk) for x in kucuk)
    return buyuk == kucuk


def bildirim_var(sinyal: str, kanit: dict | None = None) -> bool:
    kanit = kanit or {}
    for r in db.query("SELECT kanit FROM bildirimler WHERE hasta_id=? AND sinyal=?", (_hid(), sinyal)):
        if _kanit_kapsar(_json(r["kanit"], {}), kanit):
            return True
    return False


def bildirim_yaz(seviye: str, sinyal: str, baslik: str, metin: str, kanit: dict | None = None) -> dict:
    """Refakatci bildirimi (kaynak='ai'). Yalnizca 'sari' | 'turuncu'; 'kirmizi' ValueError (yalniz kural motoru).
    Ayni sinyal + kanit icin tekrar yazmaz. Doner {"yazildi": bool, "id": str|None}."""
    if seviye not in AI_SEVIYELERI:
        raise ValueError(f"AI yalnizca {AI_SEVIYELERI} seviyesinde bildirim yazabilir: {seviye!r}")
    kanit = kanit or {}
    if bildirim_var(sinyal, kanit):
        return {"yazildi": False, "id": None}
    bid = db.insert("bildirimler", _zaman_alani({
        "hasta_id": _hid(), "seviye": seviye, "kaynak": "ai", "sinyal": sinyal, "baslik": baslik,
        "metin": metin, "kanit": kanit}, "olusturuldu"))
    return {"yazildi": True, "id": bid}


def bildirim_sayilari(tarih: str | None = None) -> dict:
    bas, bit = _gun(tarih)
    sayi = {"sari": 0, "turuncu": 0, "kirmizi": 0}
    for r in db.query("SELECT seviye, COUNT(*) AS n FROM bildirimler WHERE hasta_id=? AND olusturuldu >= ? "
                      "AND olusturuldu < ? GROUP BY seviye", (_hid(), bas, bit)):
        sayi[str(r["seviye"])] = int(r["n"])
    return sayi


def cikti_yaz(tur: str, metin: str, ses_yolu: str | None = None) -> str:
    """Hastanin uygulamasinda gorunecek cikti (hasta_ciktilari). Doner id."""
    if tur not in CIKTI_TURLERI:
        raise ValueError(f"gecersiz cikti turu: {tur!r}")
    row = {"hasta_id": _hid(), "tur": tur, "metin": metin}
    if ses_yolu:
        row["ses_yolu"] = ses_yolu
    return db.insert("hasta_ciktilari", _zaman_alani(row, "olusturuldu"))


# --- kayitlar ve mesajlar -----------------------------------------------------------------------

def kayit_yaz(transkript: str, yapilandirilmis: dict) -> str:
    return db.insert("kayitlar", _zaman_alani({
        "hasta_id": _hid(), "transkript": transkript, "yapilandirilmis": yapilandirilmis or {}}, "zaman"))


def bugunku_kayitlar() -> list[dict]:
    bas, bit = _gun(None)
    rows = db.query("SELECT id, zaman, transkript, yapilandirilmis FROM kayitlar "
                    "WHERE hasta_id=? AND zaman >= ? AND zaman < ? ORDER BY zaman", (_hid(), bas, bit))
    return [{"id": str(r["id"]), "zaman": yerel(r["zaman"]), "transkript": r["transkript"],
             "yapilandirilmis": _json(r["yapilandirilmis"], {})} for r in rows]


def bekleyen_mesajlar(simdi: str | datetime | None = None) -> list[dict]:
    """Iletim zamani gelmis, henuz iletilmemis refakatci mesajlari."""
    s = _iso(simdi) if simdi is not None else session.now_iso()
    rows = db.query("SELECT id, yazan_id, metin, ses_yolu, iletim_zamani FROM refakatci_mesajlari "
                    "WHERE hasta_id=? AND durum='bekliyor' AND (iletim_zamani IS NULL OR iletim_zamani <= ?) "
                    "ORDER BY iletim_zamani", (_hid(), s))
    return [{"id": str(r["id"]), "yazan_id": r.get("yazan_id"), "metin": r.get("metin"),
             "ses_yolu": r.get("ses_yolu"), "iletim_zamani": yerel(r.get("iletim_zamani"))} for r in rows]


def mesaj_iletildi(mesaj_id: str, zaman: str | datetime | None = None) -> bool:
    z = _iso(zaman) if zaman is not None else session.now_iso()
    return db.execute("UPDATE refakatci_mesajlari SET durum='iletildi', iletildigi_zaman=? WHERE id=? AND hasta_id=?",
                      (z, mesaj_id, _hid())) > 0


# --- raporlar ----------------------------------------------------------------------------------

def rapor_var(tur: str, tarih: str) -> bool:
    bas, bit = _gun(tarih)
    return db.one("SELECT id FROM raporlar WHERE hasta_id=? AND tur=? AND aralik_bas >= ? AND aralik_bas < ?",
                  (_hid(), tur, bas, bit)) is not None


def rapor_yaz(tur: str, aralik_bas: str | datetime, aralik_bit: str | datetime, icerik: dict) -> str:
    return db.insert("raporlar", _zaman_alani({
        "hasta_id": _hid(), "tur": tur, "aralik_bas": _iso(aralik_bas), "aralik_bit": _iso(aralik_bit),
        "icerik": icerik}, "olusturuldu"))


def gunluk_ozet_yaz(tarih: str, ozet: str) -> None:
    db.execute("INSERT INTO gunluk_ozetler (id, hasta_id, tarih, ozet) VALUES (?,?,?,?) "
               "ON CONFLICT (hasta_id, tarih) DO UPDATE SET ozet = excluded.ozet",
               (db.new_id(), _hid(), str(tarih)[:10], ozet))
