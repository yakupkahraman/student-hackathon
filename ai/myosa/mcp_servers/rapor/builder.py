"""Rapor olusturma mantigi. Hasta ve saat oturumdan gelir (``session``); ortak veri ``kaynak`` uzerinden okunur.

Hafiza verisi (unutulanlar, bekleyen anilar) ``ai`` tablolarindan dogrudan okunur (recall_events, memories).
Saglik/teshis dili yoktur: yalnizca gozlem ozeti; sonda hekime yonlendirme.

Disariya acik: ``aksam_raporu_yaz`` (servis de cagirir), ``build_weekly``, ``create_doctor``, ``rapor_getir``.
"""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta

from myosa.common import db, kaynak, session
from myosa.rules.geo import bolge_icinde, ev_ile, haversine_m

VERI_YOK = "veri yok"
DOKTOR_NOTU = "Bu değişiklikleri doktorunuzla paylaşmanız iyi olabilir."
GOZLEM_NOTU = "Bu bir gözlem özetidir; değişiklik fark ederseniz doktorunuza danışın."
DISCLAIMER = ("Bu özet yalnızca günlük gözlemlere dayanır; tıbbi bir değerlendirme değildir. "
              "Yorum için lütfen hekiminize danışın.")
UNUTMA = ("forgot", "confused")


# ---------------------------------------------------------------- yardimcilar

def _tarih(t: str | None) -> str:
    return date.fromisoformat(str(t)[:10]).isoformat() if t else session.today()


def _gun(t: str, geri: int = 0) -> str:
    return (date.fromisoformat(t) - timedelta(days=geri)).isoformat()


def _sonraki(t: str) -> str:
    return _gun(t, -1)


def _json(v, varsayilan):
    if v is None or v == "":
        return varsayilan
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return varsayilan
    return v


def _hm(ts: str) -> str:
    return str(ts)[11:16]


def _donem(hm: str) -> str:
    h = int(hm[:2])
    return ("Gece" if h < 6 else "Sabah" if h < 12 else "Öğleden sonra" if h < 16 else "Akşamüstü" if h < 20 else "Akşam")


def _saydir(rows: list[dict], alan: str = "topic") -> list[dict]:
    c: dict[str, int] = {}
    for r in rows:
        c[r[alan]] = c.get(r[alan], 0) + 1
    return [{"konu": k, "sayi": v} for k, v in sorted(c.items(), key=lambda x: -x[1])]


def _simdi_hm(tarih: str) -> str:
    """Bugunse su anki 'HH:MM'; gecmis gunse '99:99' (hepsi vakti gelmis sayilir)."""
    now = session.now()
    return now.strftime("%H:%M") if tarih == now.date().isoformat() else "99:99"


def _ilac_dozlari(tarih: str, saatler: list[dict], kayitlar: list[dict]) -> list[dict]:
    kayit = {k["ilac_saati_id"]: k for k in kayitlar}
    simdi = _simdi_hm(tarih)
    out = []
    for s in saatler:
        k = kayit.get(s["id"])
        durum = "alındı" if k else ("henüz zamanı gelmedi" if s["saat"] > simdi else "alınmadı")
        out.append({"etiket": s["etiket"], "saat": s["saat"], "alindi": k is not None, "durum": durum,
                    "zaman": (k["alindi_zamani"] or "")[11:16] if k else None, "kaynak": k["kaynak"] if k else None})
    return sorted(out, key=lambda d: d["saat"])


def _bugun_mu(tarih: str) -> bool:
    return tarih == session.today()


def _konum_ozeti(tarih: str) -> dict:
    ev = kaynak.ev()
    simdi = session.now_iso()
    pts = [k for k in kaynak.konumlar(tarih) if k["zaman"] <= simdi]
    if not pts or ev["enlem"] is None:
        return {"olcum": 0, "bolge_disi": 0, "cikis_sayisi": 0, "en_uzak_m": None, "olaylar": [], "ozet": VERI_YOK, "veri": False}
    bl = ev_ile(kaynak.guvenli_bolgeler(), ev)
    icinde, olaylar, disi, en_uzak = True, [], 0, 0
    for k in pts:
        i = bolge_icinde(bl, k["enlem"], k["boylam"], _hm(k["zaman"])) is not None
        d = round(haversine_m(k["enlem"], k["boylam"], ev["enlem"], ev["boylam"]))
        en_uzak = max(en_uzak, d)
        disi += 0 if i else 1
        if icinde and not i:
            olaylar.append({"tur": "cikis", "saat": _hm(k["zaman"]), "evden_uzaklik_m": d})
        elif not icinde and i:
            olaylar.append({"tur": "donus", "saat": _hm(k["zaman"]), "evden_uzaklik_m": d})
        icinde = i
    cik = sum(1 for o in olaylar if o["tur"] == "cikis")
    ozet = "Gün boyu güvenli bölgelerdeydi." if not disi else "Gün içinde güvenli bölge dışında görüldü."
    if not icinde:
        ozet += " Şu an güvenli bölgelerin dışında görünüyor."
    return {"olcum": len(pts), "bolge_disi": disi, "cikis_sayisi": cik, "en_uzak_m": en_uzak, "olaylar": olaylar,
            "su_an_disarida": not icinde, "ozet": ozet, "veri": True}


def _bekleyen_anilar() -> int:
    r = db.query("SELECT status, COUNT(*) AS n FROM memories WHERE patient_id=? AND status IN ('pending','conflict') "
                 "GROUP BY status", (session.current().patient_id,))
    return sum(int(x["n"]) for x in r)


# ---------------------------------------------------------------- aksam raporu

def rapor_getir(tur: str, tarih: str) -> tuple[str, dict] | None:
    """Gune ait mevcut rapor (id, icerik). ``kaynak`` yalniz var/yok bilir; icerik icin dogrudan okunur."""
    bas, bit = f"{tarih}T00:00:00", f"{_sonraki(tarih)}T00:00:00"
    r = db.one("SELECT id, icerik FROM raporlar WHERE hasta_id=? AND tur=? AND aralik_bas >= ? AND aralik_bas < ? "
               "ORDER BY olusturuldu DESC LIMIT 1", (session.current().patient_id, tur, bas, bit))
    return (str(r["id"]), _json(r["icerik"], {})) if r else None


def _ozet_metni(ad: str, c: dict) -> str:
    s = []
    parcalar = []
    if c["unutulan_sayisi"]:
        parcalar.append(f"{c['unutulan_sayisi']} konuyu unuttu")
    if c["tekrar_toplam"]:
        parcalar.append(f"{c['tekrar_toplam']} soruyu tekrar sordu")
    s.append(f"{ad} bugün " + ", ".join(parcalar) + "." if parcalar
             else f"{ad} için bugün belirgin bir unutma ya da tekrar eden soru kaydı yok.")
    d = c["dozlar"]
    if d:
        alinmayan = sum(1 for x in d if x["durum"] == "alınmadı")
        bekleyen = sum(1 for x in d if x["durum"] == "henüz zamanı gelmedi")
        if alinmayan:
            s.append(f"{alinmayan} ilaç saati teyit edilmedi.")
        elif bekleyen:
            s.append("Vakti gelen ilaçlar teyit edildi.")
        else:
            s.append("İlaçlar teyit edildi.")
    n, donemler = c["huzursuzluk"], c["huzursuzluk_donemleri"]
    if n:
        if len(donemler) == 1:
            s.append(f"{donemler[0]} kısa bir huzursuzluk oldu." if n == 1 else f"{donemler[0]} {n} kez huzursuzluk oldu.")
        else:
            s.append(f"Gün içinde {n} kez huzursuzluk oldu.")
    elif c["gozlem_var"]:
        s.append("Belirgin bir huzursuzluk gözlenmedi.")
    if c["konum"]["veri"]:
        s.append(c["konum"]["ozet"])
    if c["bekleyen_anilar"]:
        s.append(f"Onayınızı bekleyen {c['bekleyen_anilar']} anı var.")
    return " ".join(s)


def _oneriler(c: dict) -> list[str]:
    o = []
    if c["huzursuzluk"]:
        sak = kaynak.sakinlestirenler()
        o.append(f"Huzursuzluk anlarında {sak[0]} iyi gelebilir." if sak
                 else "Akşam saatlerinde ortamı sakin ve tanıdık tutmak iyi gelebilir.")
    if any(x["durum"] == "alınmadı" for x in c["dozlar"]):
        o.append("Teyit edilmeyen ilaç saatini hasta ile birlikte ilaç ekranından kontrol edebilirsiniz.")
    if c["bekleyen_anilar"]:
        o.append("Bekleyen anıları gözden geçirip onaylamanız hafıza kayıtlarını güncel tutar.")
    if c["tekrar_toplam"] >= 3:
        o.append("Sık sorulan sorunun cevabını görünür bir yere not olarak koymak rahatlatabilir.")
    return o[:2] + [GOZLEM_NOTU]


def _aksam_icerik(tarih: str) -> dict:
    pid = session.current().patient_id
    bas, bit = tarih, _sonraki(tarih)
    saatler = kaynak.ilac_saatleri()
    dozlar = _ilac_dozlari(tarih, saatler, kaynak.ilac_kayitlari(tarih))
    rec = db.query("SELECT ts, topic, outcome FROM recall_events WHERE patient_id=? AND ts>=? AND ts<? ORDER BY ts",
                   (pid, bas, bit))
    obs = db.query("SELECT ts, kind, severity, note FROM observations WHERE patient_id=? AND ts>=? AND ts<? ORDER BY ts",
                   (pid, bas, bit))
    kayitlar = kaynak.bugunku_kayitlar() if _bugun_mu(tarih) else []
    unutulan = _saydir([r for r in rec if r["outcome"] in UNUTMA])
    tekrar_rec = [r for r in rec if r["outcome"] == "repeated_question"]
    tekrar_kayit = sum(1 for k in kayitlar if (k.get("yapilandirilmis") or {}).get("tekrar_eden_soru"))
    agit = [o for o in obs if o["kind"] == "agitation"]
    donemler = sorted({_donem(_hm(o["ts"])) for o in agit})
    ruh = [str(k["yapilandirilmis"]["ruh_hali"]) for k in kayitlar if (k.get("yapilandirilmis") or {}).get("ruh_hali")]
    konum = _konum_ozeti(tarih)
    c = {"unutulan_sayisi": sum(u["sayi"] for u in unutulan), "tekrar_toplam": len(tekrar_rec) + tekrar_kayit,
         "dozlar": dozlar, "huzursuzluk": len(agit), "huzursuzluk_donemleri": donemler,
         "gozlem_var": bool(obs or kayitlar), "konum": konum, "bekleyen_anilar": _bekleyen_anilar()}
    return {
        "tarih": tarih,
        "kaynak": "ai",
        "hasta": kaynak.ad(),
        "ozet": _ozet_metni(kaynak.ad() or "Hasta", c),
        "oneriler": _oneriler(c),
        "uyarilar": kaynak.bildirim_sayilari(tarih),
        "ilaclar": dozlar,
        "konum": konum,
        "unutulanlar": unutulan,
        "tekrar_eden_sorular": _saydir(tekrar_rec),
        "tekrar_eden_soru": c["tekrar_toplam"],
        "ruh_hali": {"huzursuzluk_sayisi": len(agit), "donemler": donemler, "bildirilen": ruh[-3:],
                     "gozlemler": [{"saat": _hm(o["ts"]), "tur": o["kind"], "siddet": o["severity"], "not": o["note"]}
                                   for o in obs]},
        "bekleyen_anilar": c["bekleyen_anilar"],
        "konusma_sayisi": len(kayitlar),
    }


def aksam_raporu_yaz(tarih: str | None = None) -> dict:
    """Aileye aksam raporu: {"rapor_id", "yeni": bool, "icerik"}. Idempotent (gun basina bir rapor).

    Hasta ve saat oturumdan gelir. tarih None ise hastanin yerel bugunu.
    """
    t = _tarih(tarih)
    if kaynak.rapor_var("aksam", t):
        mevcut = rapor_getir("aksam", t)
        if mevcut:
            return {"rapor_id": mevcut[0], "yeni": False, "icerik": mevcut[1]}
    icerik = _aksam_icerik(t)
    rid = kaynak.rapor_yaz("aksam", f"{t}T00:00:00", f"{_sonraki(t)}T00:00:00", icerik)
    kaynak.gunluk_ozet_yaz(t, icerik["ozet"])
    return {"rapor_id": rid, "yeni": True, "icerik": icerik}


# ---------------------------------------------------------------- haftalik ve doktor

def _gunluk(gun: int, konum: bool = False) -> list[dict]:
    """Son ``gun`` gunun (bugun dahil) gunluk olculeri, eskiden yeniye."""
    pid = session.current().patient_id
    bitis = session.today()
    bas = _gun(bitis, gun - 1)
    bit = _sonraki(bitis)
    obs = db.query("SELECT ts, kind FROM observations WHERE patient_id=? AND ts>=? AND ts<?", (pid, bas, bit))
    rec = db.query("SELECT ts, outcome FROM recall_events WHERE patient_id=? AND ts>=? AND ts<?", (pid, bas, bit))
    vit = db.query("SELECT ts, heart_rate FROM vitals WHERE patient_id=? AND ts>=? AND ts<? AND heart_rate IS NOT NULL",
                   (pid, bas, bit))
    uyku = db.query("SELECT date, minutes, awakenings FROM sleep_sessions WHERE patient_id=? AND date>=? AND date<?",
                    (pid, bas, bit))
    saatler = kaynak.ilac_saatleri()
    out = []
    for i in range(gun - 1, -1, -1):
        d = _gun(bitis, i)
        o = [x for x in obs if str(x["ts"])[:10] == d]
        r = [x for x in rec if str(x["ts"])[:10] == d]
        h = [x["heart_rate"] for x in vit if str(x["ts"])[:10] == d]
        u = [x for x in uyku if str(x["date"])[:10] == d]
        doz = _ilac_dozlari(d, saatler, kaynak.ilac_kayitlari(d))
        alinan = sum(1 for x in doz if x["alindi"])
        veri = bool(o or r or h or u or alinan)
        iyi = sum(1 for x in r if x["outcome"] == "remembered")
        kotu = sum(1 for x in r if x["outcome"] in UNUTMA)
        g = {"tarih": d, "veri": veri,
             "tekrar_soru": sum(1 for x in o if x["kind"] == "repeat_question") + sum(1 for x in r if x["outcome"] == "repeated_question"),
             "huzursuzluk": sum(1 for x in o if x["kind"] == "agitation"),
             "unutma": sum(1 for x in r if x["outcome"] == "forgot"), "karisiklik": sum(1 for x in r if x["outcome"] == "confused"),
             "hatirlama_orani": round(iyi / (iyi + kotu), 2) if iyi + kotu else None,
             "nabiz": round(sum(h) / len(h), 1) if h else None,
             "uyku_dk": sum(x["minutes"] or 0 for x in u) if u else None,
             "uyanma": sum(x["awakenings"] or 0 for x in u) if u else None,
             "ilac_alinan": alinan,
             "ilac_kacirilan": sum(1 for x in doz if x["durum"] == "alınmadı") if veri else 0}
        if konum:
            g["konum_cikis"] = _konum_ozeti(d)["cikis_sayisi"]
        out.append(g)
    return out


def _trend(vals: list[float | None], ad: str, birim: str = "") -> str:
    xs = [v for v in vals if v is not None]
    if len(xs) < 4:
        return f"{ad}: {VERI_YOK}."
    k = len(xs) // 2
    a, b = sum(xs[:k]) / k, sum(xs[k:]) / (len(xs) - k)
    if a == 0 and b == 0:
        return f"{ad}: bu dönemde hiç görülmedi."
    ch = (b - a) / max(abs(a), 1e-9)
    if abs(ch) < 0.15:
        return f"{ad} dönem boyunca benzer seyretti (ortalama {sum(xs) / len(xs):.1f}{birim})."
    return f"{ad} ikinci yarıda {'arttı' if ch > 0 else 'azaldı'} ({a:.1f}{birim} → {b:.1f}{birim})."


def build_weekly(now: datetime | None = None) -> dict:
    """Son 7 gunun egilim raporu (aile icin; yazilmaz)."""
    g = _gunluk(7, konum=True)
    alinan = sum(x["ilac_alinan"] for x in g)
    kac = sum(x["ilac_kacirilan"] for x in g)
    col = lambda k: [x[k] if x["veri"] else None for x in g]
    cumleler = [
        _trend(col("tekrar_soru"), "Tekrar eden soru sayısı"),
        _trend(col("huzursuzluk"), "Huzursuzluk"),
        _trend(col("hatirlama_orani"), "Hatırlama oranı"),
        _trend([(u / 60 if u else None) for u in col("uyku_dk")], "Uyku süresi", " sa"),
        _trend(col("nabiz"), "Ortalama nabız", " atım"),
        (f"Bu hafta {kac} ilaç saati teyit edilmedi." if kac else "Bu hafta teyit edilmeyen ilaç saati olmadı.")
        if alinan + kac else f"İlaç: {VERI_YOK}.",
    ]
    ad = kaynak.ad() or "Hasta"
    return {"tur": "haftalik", "tarih": g[-1]["tarih"], "kaynak": "ai", "baslangic": g[0]["tarih"], "bitis": g[-1]["tarih"],
            "hasta": ad, "gunler": g, "ilac": {"alinan": alinan, "kacirilan": kac},
            "egilimler": cumleler, "ozet": f"{ad} için son 7 günün özeti: " + " ".join(cumleler[:2]),
            "oneriler": [GOZLEM_NOTU]}


def _degisiklikler(g: list[dict]) -> list[dict]:
    """Son 3 gun, oncesine gore belirgin artmissa kisa gozlem notu (degisimi izler)."""
    if len(g) < 7:
        return []
    son, once = g[-3:], g[:-3]
    out = []
    for alan, ad in (("tekrar_soru", "Tekrar eden soru"), ("huzursuzluk", "Huzursuzluk")):
        a = sum(x[alan] for x in once) / len(once)
        b = sum(x[alan] for x in son) / len(son)
        if b - a >= 1 and b >= 1.5 * max(a, 0.01):
            out.append({"alan": alan, "yorum": f"{ad} son günlerde alışılmışın üzerinde ({a:.1f} → {b:.1f})."})
    return out


def build_doctor(days: int = 14) -> dict:
    days = max(1, min(int(days), 30))
    g = _gunluk(days)
    pid = session.current().patient_id
    bas, bit = g[0]["tarih"], _sonraki(g[-1]["tarih"])
    rec = db.query("SELECT topic, outcome FROM recall_events WHERE patient_id=? AND ts>=? AND ts<?", (pid, bas, bit))
    obs = db.query("SELECT ts, kind, note, source FROM observations WHERE patient_id=? AND ts>=? AND ts<?", (pid, bas, bit))
    tekrar = sum(x["tekrar_soru"] for x in g)
    huzur = sum(x["huzursuzluk"] for x in g)
    iyi = sum(1 for r in rec if r["outcome"] == "remembered")
    kotu = sum(1 for r in rec if r["outcome"] in UNUTMA)
    sik = {"tekrar_eden_soru": tekrar, "unutma": sum(x["unutma"] for x in g), "karisiklik": sum(x["karisiklik"] for x in g),
           "huzursuzluk": huzur, "kaybolma_dolasma": sum(1 for o in obs if o["kind"] == "wandering"),
           "gunluk_ortalama_tekrar_soru": round(tekrar / days, 1),
           "hatirlama_orani": round(iyi / (iyi + kotu), 2) if iyi + kotu else None}
    en_cok = _saydir([r for r in rec if r["outcome"] in UNUTMA + ("repeated_question",)])[:5]
    uykular = [x["uyku_dk"] for x in g if x["uyku_dk"]]
    uyku = ({"ortalama_saat": round(sum(uykular) / len(uykular) / 60, 1), "gun": len(uykular)} if uykular else VERI_YOK)
    nabizlar = [x["nabiz"] for x in g if x["nabiz"]]
    alinan = sum(x["ilac_alinan"] for x in g)
    kac = sum(x["ilac_kacirilan"] for x in g)
    uyum = {"alinan": alinan, "kacirilan": kac, "uyum_yuzdesi": round(100 * alinan / (alinan + kac)) if alinan + kac else None}
    h = kaynak.hasta() or {}
    pencere = {"baslangic": h.get("gun_batimi_bas") or "16:00", "bitis": h.get("gun_batimi_bit") or "20:00"}
    degis = _degisiklikler(g)
    aile = [{"tarih": str(o["ts"])[:10], "tur": o["kind"], "not": o["note"]} for o in obs
            if o["source"] == "family" and o["note"]][-10:]
    ad = kaynak.ad() or "Hasta"
    cumle = [f"Son {days} günde günlük ortalama {sik['gunluk_ortalama_tekrar_soru']} tekrar eden soru, "
             f"toplam {huzur} huzursuzluk gözlemi kaydedildi.",
             f"Günbatımı penceresi {pencere['baslangic']}–{pencere['bitis']}."]
    if uyum["uyum_yuzdesi"] is not None:
        cumle.append(f"İlaç saatlerinin yaklaşık %{uyum['uyum_yuzdesi']}'i teyit edildi.")
    if degis:
        cumle.append("Son günlerde alışılmışın dışında değişimler var; ayrıntılar aşağıda.")
    return {"tur": "doktor_ozeti", "kaynak": "ai", "tarih": g[-1]["tarih"], "hasta": ad, "baslangic": g[0]["tarih"],
            "bitis": g[-1]["tarih"], "gun_sayisi": days, "ozet": " ".join(cumle), "siklik": sik, "en_sik_konular": en_cok,
            "gunbatimi_penceresi": pencere, "uyku": uyku,
            "ortalama_nabiz": round(sum(nabizlar) / len(nabizlar), 1) if nabizlar else VERI_YOK,
            "ilac_uyumu": uyum, "dikkat_ceken_degisiklikler": degis, "aile_notlari": aile,
            "oneriler": [DOKTOR_NOTU] if degis else [], "uyari": DISCLAIMER}


def create_doctor(days: int = 14) -> tuple[str, dict]:
    rapor = build_doctor(days)
    rid = kaynak.rapor_yaz("haftalik_doktor", f"{rapor['baslangic']}T00:00:00", f"{_sonraki(rapor['bitis'])}T00:00:00", rapor)
    return rid, rapor


def rapor_oku(report_id: str) -> dict | None:
    """Kayitli raporu id ile getirir (oturum hastasina ait olmali). Gecersiz id -> None."""
    try:
        uuid.UUID(str(report_id))
    except ValueError:
        return None
    return db.one("SELECT id, tur, aralik_bas, aralik_bit, icerik, olusturuldu FROM raporlar WHERE id=? AND hasta_id=?",
                  (str(report_id), session.current().patient_id))
