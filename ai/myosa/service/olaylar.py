"""POST /events islemcisi (arka plan). Olay Supabase pg_net/pg_cron'dan gelir (docs/api.md).

Her olay ``session.oturum(hasta_id, 'sistem', now=zaman)`` icinde islenir. Hata bir olayin digerlerini
bozmaz: her adim kendi try/except'i icinde loglanir. Kural motoru KIRMIZI bildirim uretebilir, AI uretemez;
bu modul kural motorunun actigi acil durumlara dokunmaz.
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo

from myosa.ajanlar import mcp_pool, orchestrator
from myosa.ajanlar.util import find_dicts, find_key
from myosa.common import audit, config, db, kaynak, session
from myosa.common.embedding import embed

log = logging.getLogger("myosa.olay")


# ------------------------------------------------------------------ yardimcilar
def _json(v: Any, varsayilan: Any) -> Any:
    if v is None or v == "":
        return varsayilan
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return varsayilan
    return v


def _arac(sunucu: str, arac: str, **kw) -> dict | None:
    """Sunucu aracini surec icinde duz fonksiyon olarak cagirir (rol: sistem). Yoksa/bozuksa None."""
    try:
        mod = mcp_pool._modul(sunucu)
        fn = mod.srv.araclar[arac]
        r = fn(**kw)
        return r if isinstance(r, dict) else None
    except Exception:
        log.exception("%s.%s cagrisi basarisiz", sunucu, arac)
        return None


def _hm_dk(s: str) -> int:
    return int(s[:2]) * 60 + int(s[3:5])


def aralikta(simdi: datetime, bas: str | None, bit: str | None) -> bool:
    """'HH:MM' araligi; gece yarisini asabilir (22:00-07:00)."""
    if not bas or not bit:
        return False
    d, b, e = simdi.hour * 60 + simdi.minute, _hm_dk(bas), _hm_dk(bit)
    return b <= d < e if b <= e else (d >= b or d < e)


def _zaman_param(dt: datetime) -> str:
    """SQLite: naive yerel ISO. Supabase: timestamptz kolonlari icin ofsetli ISO."""
    if config.backend() == "sqlite":
        return dt.isoformat(timespec="seconds")
    return dt.replace(tzinfo=ZoneInfo(config.HASTA_SAAT_DILIMI)).isoformat(timespec="seconds")


# ------------------------------------------------------------------ refakatci mesaji teslimi
def mesajlari_ilet(simdi: datetime | None = None) -> int:
    """Zamani gelmis mesajlari hasta_ciktilari'na yazar, 'iletildi' yapar. Doner: iletilen sayisi."""
    simdi = simdi or session.now()
    yazanlar = {r["user_id"]: r for r in kaynak.refakatciler()}
    n = 0
    for m in kaynak.bekleyen_mesajlar(simdi):
        yazan = yazanlar.get(str(m.get("yazan_id")))
        ad = (yazan["ad"].split() or ["Yakının"])[0] if yazan else "Bir yakının"
        if not m.get("metin"):
            metin = f"{ad} sana sesli bir mesaj bıraktı."
        else:
            metin = f"{ad} sana bir mesaj bıraktı: {m['metin']}"
        kaynak.cikti_yaz("refakatci_mesaji", metin, m.get("ses_yolu"))
        kaynak.mesaj_iletildi(m["id"], simdi)
        n += 1
    return n


# ------------------------------------------------------------------ sohbet daveti
def _iyi_saat_mi(simdi: datetime) -> bool:
    """analiz.get_good_window iyi bir saat diyorsa True. Beklenen sekil esnektir: saat listesi, aralik ya da bayrak."""
    r = _arac("analiz", "get_good_window")
    if not r or r.get("ok") is False:
        return False
    bayrak = find_key(r, ("simdi_uygun", "su_an_iyi", "simdi_iyi", "uygun_mu"))
    if isinstance(bayrak, bool):
        return bayrak
    dk = simdi.hour * 60 + simdi.minute
    for d in find_dicts(r, ("baslangic", "bitis")):
        try:
            if _hm_dk(str(d["baslangic"])) <= dk < _hm_dk(str(d["bitis"])):
                return True
        except (KeyError, ValueError, TypeError):
            continue
    for d in find_dicts(r, ("saat", "hour")):
        try:
            s = d.get("saat", d.get("hour"))
            h = int(str(s)[:2]) if not isinstance(s, int) else s
            if h == simdi.hour:
                return True
        except (ValueError, TypeError):
            continue
    saatler = find_key(r, ("saatler", "iyi_saatler", "pencereler", "onerilen_saatler"))
    if isinstance(saatler, list):
        for s in saatler:
            if isinstance(s, (str, int)):
                try:
                    h = s if isinstance(s, int) else int(str(s)[:2])
                    if h == simdi.hour:
                        return True
                except ValueError:
                    continue
    return False


def davet_metni(simdi: datetime) -> str:
    """Kisa, sicak davet; profildeki bir sakinlestirici konuyu kullanir (LLM yok)."""
    ad = kaynak.ad()
    konular = kaynak.sakinlestirenler()
    selam = f"Merhaba {ad}, " if ad else "Merhaba, "
    if konular:
        konu = konular[(simdi.timetuple().tm_yday + simdi.hour) % len(konular)]
        return f"{selam}biraz sohbet etmek ister misin? Şunu konuşmak iyi gelebilir: {konu}."
    return f"{selam}biraz sohbet etmek ister misin? Seninle konuşmak güzel olur."


def sohbet_daveti_planla(simdi: datetime | None = None) -> str | None:
    """Sessiz saatte ya da son 2 saatte davet varsa ya da saat iyi degilse hicbir sey yapmaz. Doner: cikti id'si."""
    simdi = simdi or session.now()
    h = kaynak.hasta()
    if not h or aralikta(simdi, h.get("sessiz_saat_bas"), h.get("sessiz_saat_bit")):
        return None
    son = db.one("SELECT id FROM hasta_ciktilari WHERE hasta_id=? AND tur='sohbet_daveti' AND olusturuldu >= ?",
                 (session.current().patient_id, _zaman_param(simdi - timedelta(hours=2))))
    if son or not _iyi_saat_mi(simdi):
        return None
    return kaynak.cikti_yaz("sohbet_daveti", davet_metni(simdi))


# ------------------------------------------------------------------ kural sinyalleri
def beyan_konum_uyusmazligi(kanit: dict) -> dict:
    kanit = kanit or {}
    beyan = None
    if kanit.get("kayit_id"):
        r = db.one("SELECT yapilandirilmis FROM kayitlar WHERE id=? AND hasta_id=?",
                   (kanit["kayit_id"], session.current().patient_id))
        beyan = _json(r["yapilandirilmis"], {}).get("yer_beyani") if r else None
    konum = kaynak.son_konum()
    yer = (konum or {}).get("bilinen_yer") or "başka bir yerde"
    ad = kaynak.ad() or "Hasta"
    metin = f'{ad} "{beyan}" olduğunu söyledi ama konumu {yer} görünüyor.' if beyan else \
        f"{ad} bulunduğu yeri farklı söyledi ama konumu {yer} görünüyor."
    return kaynak.bildirim_yaz("sari", "beyan_konum_uyusmazligi", "Söylenen yer ile konum farklı", metin, kanit)


YOL_YEDEK = "Sakin ol, yanındayım. Eve birlikte yürüyelim; istersen yakınlarını arayabilirim."


def yol_tarifi_yaz() -> str:
    r = _arac("konum", "get_route_home")
    metin = find_key(r, ("metin", "tarif")) if r and r.get("ok") is not False else None
    if not metin:
        adimlar = find_key(r, ("adimlar",)) if r else None
        metin = " ".join(str(a) for a in adimlar) if isinstance(adimlar, list) else None
    if isinstance(metin, list):
        metin = " ".join(str(a) for a in metin)
    return kaynak.cikti_yaz("yol_tarifi", str(metin or YOL_YEDEK))


def kural_sinyali(veri: dict) -> str:
    sinyal = (veri or {}).get("sinyal")
    kanit = (veri or {}).get("kanit") or {}
    if sinyal == "beyan_konum_uyusmazligi":
        beyan_konum_uyusmazligi(kanit)
    elif sinyal == "plansiz_cikis":
        yol_tarifi_yaz()                               # bildirim yazilmaz (kural motoru sari bildirimi zaten yazdi)
    elif sinyal == "kacirilan_davet":
        log.info("kacirilan_davet: %s", kanit)
    else:
        log.info("bilinmeyen kural sinyali: %s", sinyal)
    return str(sinyal)


# ------------------------------------------------------------------ veri degisti
def not_hafizaya(kayit_id: str) -> bool:
    """Refakatcinin notunu ai.memories'e ONAYLI ani olarak ekler (source='refakatci'). Tekrar eklemez."""
    pid = session.current().patient_id
    conv = f"not-{kayit_id}"
    if db.one("SELECT id FROM memories WHERE patient_id=? AND conversation_id=?", (pid, conv)):
        return False
    n = db.one("SELECT metin, yazan_id FROM notlar WHERE id=? AND hasta_id=?", (kayit_id, pid))
    if not n or not (n.get("metin") or "").strip():
        return False
    metin, simdi = n["metin"].strip(), session.now_iso()
    db.insert("memories", {
        "patient_id": pid, "kind": "fact", "content": metin, "status": "approved", "source": "refakatci",
        "created_by_agent": "olay", "conversation_id": conv, "embedding": embed(metin),
        "created_at": simdi, "reviewed_at": simdi, "reviewed_by": str(n["yazan_id"]) if n.get("yazan_id") else None})
    return True


def veri_degisti(veri: dict) -> str:
    tablo = (veri or {}).get("tablo")
    kayit_id = (veri or {}).get("kayit_id")
    if tablo == "refakatci_mesajlari":
        mesajlari_ilet()
    elif tablo == "notlar" and kayit_id:
        not_hafizaya(str(kayit_id))
    else:
        audit.record("servis", "veri_degisti", {"tablo": tablo, "kayit_id": kayit_id})
    return str(tablo)


# ------------------------------------------------------------------ zamanlayici
def aksam_raporu() -> Any:
    """B'nin builder.aksam_raporu_yaz() fonksiyonu (idempotent; icerik.tarih yazar)."""
    from myosa.mcp_servers.rapor import builder
    return builder.aksam_raporu_yaz()


def hatirlatmalari_teslim_et(simdi: datetime) -> Any:
    from myosa.mcp_servers.bildirim import server as bildirim_server
    try:
        return bildirim_server.teslim_et_bekleyen_hatirlatmalar(simdi)
    except (TypeError, AttributeError):                 # simdi'yi metin bekleyen surum
        return bildirim_server.teslim_et_bekleyen_hatirlatmalar(simdi.isoformat(timespec="seconds"))


def _kural_motoru(hasta_id: str) -> dict | None:
    from myosa.rules import engine
    r = engine.evaluate(hasta_id)
    return r if isinstance(r, dict) else None


def risk_penceresinde_mi(simdi: datetime) -> bool:
    r = _arac("analiz", "get_risk_window")
    bas, bit = (r or {}).get("baslangic"), (r or {}).get("bitis")
    if not (bas and bit):
        h = kaynak.hasta() or {}
        bas, bit = h.get("gun_batimi_bas"), h.get("gun_batimi_bit")
    try:
        return aralikta(simdi, str(bas), str(bit))
    except (ValueError, TypeError):
        return False


async def _adim(ad: str, fn: Callable, *a) -> Any:
    """Bir tarama adimini thread'de calistirir; hata loglanir, digerleri devam eder."""
    try:
        return await asyncio.to_thread(fn, *a)
    except Exception:
        log.exception("%s adimi basarisiz", ad)
        return None


async def sinyal_tarama(hasta_id: str) -> dict:
    simdi = session.now()
    sonuc: dict[str, Any] = {}
    sonuc["mesaj"] = await _adim("mesaj teslimi", mesajlari_ilet, simdi)
    sonuc["hatirlatma"] = await _adim("hatirlatma teslimi", hatirlatmalari_teslim_et, simdi)
    kural = await _adim("kural motoru", _kural_motoru, hasta_id)
    pencere = await _adim("risk penceresi", risk_penceresinde_mi, simdi)
    if pencere or (kural and kural.get("needs_agent")):
        try:
            g = await orchestrator.run_surveillance(hasta_id, kural_sonucu=kural or {})
            sonuc["gozetim"] = g.get("ozet")
        except Exception:
            log.exception("gozetim adimi basarisiz")
    return sonuc


async def zamanlayici(hasta_id: str, veri: dict) -> Any:
    is_ = (veri or {}).get("is")
    if is_ == "aksam_raporu":
        return await asyncio.to_thread(aksam_raporu)
    if is_ == "sinyal_tarama":
        return await sinyal_tarama(hasta_id)
    if is_ == "sohbet_daveti_planla":
        return await asyncio.to_thread(sohbet_daveti_planla)
    log.info("bilinmeyen zamanlayici isi: %s", is_)
    return None


# ------------------------------------------------------------------ giris
def _parse(zaman: str | None) -> datetime | None:
    if not zaman:
        return None
    try:
        return datetime.fromisoformat(zaman.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


async def isle(tip: str, hasta_id: str, zaman: str | None = None, veri: dict | None = None) -> Any:
    """Olayi isler. Asla istisna firlatmaz (arka plan gorevi); hatalar loglanir."""
    veri = veri or {}
    try:
        with session.oturum(hasta_id, "sistem", now=_parse(zaman)):
            if await asyncio.to_thread(kaynak.hasta) is None:
                log.warning("olay: hasta bulunamadi: %s", hasta_id)
                return None
            if tip == "zamanlayici":
                return await zamanlayici(hasta_id, veri)
            if tip == "kural_sinyali":
                return await asyncio.to_thread(kural_sinyali, veri)
            if tip == "veri_degisti":
                return await asyncio.to_thread(veri_degisti, veri)
            log.info("bilinmeyen olay tipi: %s", tip)
    except Exception:
        log.exception("olay islenemedi: tip=%s hasta=%s veri=%s", tip, hasta_id, veri)
    return None
