"""Rapor olusturma mantigi: saf fonksiyonlar (patient_id ve now acik verilir).

Sunucu ve servis katmani dogrudan import edebilir. Tibbi tavsiye ve teshis yoktur.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta

from myosa.common import db
from myosa.mcp_servers.analiz import metrics

VERI_YOK = "veri yok"
DOKTOR_NOTU = "Bu değişiklikleri doktorunuzla paylaşmanız iyi olabilir."
DISCLAIMER = ("Bu özet yalnızca günlük gözlemlere dayanır; teşhis veya tıbbi değerlendirme değildir. "
              "Yorum için lütfen hekiminize danışın.")


def _day(now: datetime, back: int = 0) -> str:
    return (now.date() - timedelta(days=back)).isoformat()


def _next(date: str) -> str:
    return (datetime.fromisoformat(date).date() + timedelta(days=1)).isoformat()


def _pseudonym(pid: str) -> str:
    p = db.one("SELECT pseudonym FROM patients WHERE id=?", (pid,))
    return p["pseudonym"] if p else "Hasta"


def _hav(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _hm(ts: str) -> str:
    return ts[11:16]


# ---------------------------------------------------------------- bolumler

def hafiza_bolumu(pid: str, now: datetime, date: str) -> dict:
    rows = db.query("SELECT topic, outcome FROM recall_events WHERE patient_id=? AND ts>=? AND ts<? ORDER BY ts",
                    (pid, date, _next(date)))
    cog = metrics.daily_cognition(pid, now, date)
    if not rows:
        return {"unutulanlar": [], "tekrar_eden_sorular": [], "hatirlama_orani": None,
                "hafta_ortalamasi": cog["hafta_ort_hatirlama_orani"], "karsilastirma": VERI_YOK, "veri": False}
    forgot, rep = {}, {}
    for r in rows:
        if r["outcome"] in ("forgot", "confused"):
            forgot[r["topic"]] = forgot.get(r["topic"], 0) + 1
        elif r["outcome"] == "repeated_question":
            rep[r["topic"]] = rep.get(r["topic"], 0) + 1
    lst = lambda d: [{"konu": k, "sayi": v} for k, v in sorted(d.items(), key=lambda x: -x[1])]
    return {"unutulanlar": lst(forgot), "tekrar_eden_sorular": lst(rep),
            "hatirlama_orani": cog["hatirlama_orani"], "hafta_ortalamasi": cog["hafta_ort_hatirlama_orani"],
            "karsilastirma": cog["yorum"], "veri": True}


def ruh_hali_bolumu(pid: str, now: datetime, date: str) -> dict:
    obs = db.query("SELECT ts, kind, severity, note, source FROM observations WHERE patient_id=? AND ts>=? AND ts<? "
                   "AND kind IN ('agitation','mood','wandering','appetite','other') ORDER BY ts",
                   (pid, date, _next(date)))
    rw = metrics.risk_window(pid, now)
    if not obs:
        return {"gozlemler": [], "huzursuzluk_sayisi": 0, "risk_penceresi": rw,
                "aksam_huzursuzlugu": False, "ozet": VERI_YOK, "veri": False}
    agit = [o for o in obs if o["kind"] == "agitation"]
    a, b = rw["baslangic"], rw["bitis"]
    evening = [o for o in agit if a <= _hm(o["ts"]) < b or _hm(o["ts"]) >= "17:00"]
    gozlem = [{"saat": _hm(o["ts"]), "tur": o["kind"], "siddet": o["severity"], "not": o["note"]} for o in obs]
    ozet = (f"Bugün {len(agit)} kez huzursuzluk gözlendi." if agit else "Belirgin huzursuzluk gözlenmedi.")
    if evening:
        ozet += f" Akşam saatlerinde huzursuzluk yaşandı (en yoğun beklenen aralık {a}–{b})."
    return {"gozlemler": gozlem, "huzursuzluk_sayisi": len(agit), "risk_penceresi": rw,
            "aksam_huzursuzlugu": bool(evening), "ozet": ozet, "veri": True}


def ilac_bolumu(pid: str, now: datetime, date: str) -> dict:
    meds = db.query("SELECT * FROM medications WHERE patient_id=? AND active=1", (pid,))
    if not meds:
        return {"dozlar": [], "alinan": 0, "kacirilan": 0, "ozet": VERI_YOK, "veri": False}
    logs = db.query("SELECT medication_id, scheduled_time, taken_at FROM medication_logs WHERE patient_id=? AND date=?",
                    (pid, date))
    taken = {(l["medication_id"], l["scheduled_time"]): l["taken_at"] for l in logs}
    nowhm = now.strftime("%H:%M") if date == now.date().isoformat() else "99:99"
    dozlar, alinan, kac = [], 0, 0
    for m in meds:
        for t in sorted(json.loads(m["times"])):
            at = taken.get((m["id"], t))
            if at:
                durum, alinan = "alındı", alinan + 1
            elif t > nowhm:
                durum = "henüz zamanı gelmedi"
            else:
                durum, kac = "alınmadı", kac + 1
            dozlar.append({"ilac": m["name"], "doz": m["dose"], "saat": t, "durum": durum,
                           "alinma_saati": _hm(at) if at else None})
    dozlar.sort(key=lambda d: d["saat"])
    ozet = f"{alinan} doz alındı" + (f", {kac} doz alınmadı." if kac else ", kaçırılan doz yok.")
    return {"dozlar": dozlar, "alinan": alinan, "kacirilan": kac, "ozet": ozet, "veri": True}


def _gun_verisi_var(pid: str, now: datetime, date: str) -> bool:
    """Gunde herhangi bir kayit yoksa kacirilan doz saymayiz (veri eksikligi != kacirma)."""
    if metrics._day_values(pid, date)["_var"]:
        return True
    return bool(db.one("SELECT 1 x FROM medication_logs WHERE patient_id=? AND date=?", (pid, date)))


def saglik_bolumu(pid: str, now: datetime, date: str) -> dict:
    v = db.one("SELECT MIN(heart_rate) lo, AVG(heart_rate) av, MAX(heart_rate) hi, SUM(steps) st, COUNT(*) n "
               "FROM vitals WHERE patient_id=? AND ts>=? AND ts<? AND heart_rate IS NOT NULL", (pid, date, _next(date)))
    steps = db.one("SELECT SUM(steps) s FROM vitals WHERE patient_id=? AND ts>=? AND ts<?", (pid, date, _next(date)))
    sl = db.one("SELECT minutes, awakenings FROM sleep_sessions WHERE patient_id=? AND date=?", (pid, date))
    nabiz = ({"min": v["lo"], "ort": round(v["av"], 1), "maks": v["hi"]} if v and v["n"] else None)
    uyku = ({"saat": round(sl["minutes"] / 60, 1), "dakika": sl["minutes"], "uyanma": sl["awakenings"]}
            if sl and sl["minutes"] is not None else None)
    adim = steps["s"] if steps and steps["s"] is not None else None
    return {"nabiz": nabiz or VERI_YOK, "uyku": uyku or VERI_YOK, "adim": adim if adim is not None else VERI_YOK,
            "veri": bool(nabiz or uyku or adim is not None)}


def konum_bolumu(pid: str, now: datetime, date: str) -> dict:
    h = db.one("SELECT home_lat, home_lon, safe_radius_m FROM patients WHERE id=?", (pid,))
    rows = db.query("SELECT ts, lat, lon FROM locations WHERE patient_id=? AND ts>=? AND ts<? ORDER BY ts",
                    (pid, date, _next(date)))
    if not h or h["home_lat"] is None or not rows:
        return {"olaylar": [], "cikis_sayisi": 0, "ozet": VERI_YOK, "veri": False}
    r = h["safe_radius_m"] or 300
    olaylar, inside = [], True
    for t in rows:
        d = _hav(t["lat"], t["lon"], h["home_lat"], h["home_lon"])
        now_in = d <= r
        if inside and not now_in:
            olaylar.append({"tur": "cikis", "saat": _hm(t["ts"]), "evden_uzaklik_m": round(d)})
        elif not inside and now_in:
            olaylar.append({"tur": "donus", "saat": _hm(t["ts"]), "evden_uzaklik_m": round(d)})
        inside = now_in
    cik = sum(1 for o in olaylar if o["tur"] == "cikis")
    ozet = (f"Güvenli bölgeden {cik} kez çıkıldı." if cik else "Güvenli bölgeden çıkış olmadı.")
    if not inside:
        ozet += " Şu an güvenli bölgenin dışında görünüyor."
    return {"olaylar": olaylar, "cikis_sayisi": cik, "su_an_disarida": not inside, "ozet": ozet, "veri": True}


def onay_bolumu(pid: str) -> dict:
    rows = db.query("SELECT status, COUNT(*) n FROM memories WHERE patient_id=? AND status IN ('pending','conflict') "
                    "GROUP BY status", (pid,))
    c = {r["status"]: r["n"] for r in rows}
    p, k = c.get("pending", 0), c.get("conflict", 0)
    return {"bekleyen": p, "celisen": k, "toplam": p + k,
            "ozet": (f"{p + k} anı onayınızı bekliyor ({k} tanesi mevcut bilgiyle çelişiyor)." if p + k
                     else "Onay bekleyen anı yok.")}


def degisiklik_bolumu(pid: str, now: datetime, date: str) -> dict:
    if date != now.date().isoformat():
        return {"liste": [], "ozet": VERI_YOK, "veri": False}
    ch = metrics.detect_changes(pid, now)
    items = ch["degisiklikler"]
    if not items:
        return {"liste": [], "ozet": ch.get("aciklama") or "Kişisel normalden belirgin bir sapma yok.",
                "veri": ch.get("kaynak") == "kisisel_veri"}
    return {"liste": [{"alan": c["alan"], "yorum": c["yorum"], "bugun": c["bugun"], "normal": c["normal"]}
                      for c in items], "ozet": f"{len(items)} alanda alışılmışın dışında değişiklik var.", "veri": True}


def en_iyi_strateji(pid: str) -> str | None:
    rows = db.query("SELECT name, tried, succeeded FROM strategies WHERE patient_id=? AND tried>=3", (pid,))
    if not rows:
        return None
    best = max(rows, key=lambda r: (r["succeeded"] / r["tried"], r["tried"]))
    return best["name"] if best["succeeded"] / best["tried"] >= 0.5 else None


def yarin_onerileri(pid: str, now: datetime, bolumler: dict) -> list[str]:
    out = []
    flex = db.query("SELECT title FROM routines WHERE patient_id=? AND flexible=1", (pid,))
    gw = metrics.good_window(pid, now)
    if flex and gw.get("saatler"):
        out.append(f"Esnek etkinlikleri (örn. {flex[0]['title']}) {gw['saatler'][0]['saat']} civarına almayı deneyebilirsiniz; "
                   "bu saat genelde daha dingin geçiyor.")
    best = en_iyi_strateji(pid)
    if bolumler["ruh_hali"].get("aksam_huzursuzlugu") or bolumler["ruh_hali"].get("huzursuzluk_sayisi"):
        out.append(f"Akşam huzursuzluğunda daha önce işe yarayan yaklaşımı ({best}) tekrar deneyebilirsiniz."
                   if best else "Akşam saatlerinde ortamı sakin ve tanıdık tutmak iyi gelebilir.")
    elif best:
        out.append(f"Daha önce işe yarayan yaklaşımı ({best}) sürdürebilirsiniz.")
    if bolumler["ilaclar"].get("kacirilan"):
        out.append("Kaçırılan dozu yarın için hatırlatıcıyla desteklemek faydalı olabilir.")
    if bolumler["degisiklikler"].get("liste"):
        out.append(DOKTOR_NOTU)
    if not out:
        out.append("Bugünkü düzeni yarın da sürdürmek yeterli görünüyor.")
    return out[:3]


def _ozet(ps: str, b: dict) -> str:
    s = []
    h, r, i = b["hafiza"], b["ruh_hali"], b["ilaclar"]
    if h["veri"]:
        rep = sum(x["sayi"] for x in h["tekrar_eden_sorular"])
        s.append(f"{ps} bugün {len(h['unutulanlar'])} konuyu unuttu ve {rep} kez aynı soruyu sordu.")
    else:
        s.append(f"{ps} için bugün hafıza kaydı yok.")
    if r["veri"]:
        s.append("Akşam saatlerinde huzursuzluk görüldü." if r["aksam_huzursuzlugu"]
                 else "Gün genel olarak sakin geçti." if not r["huzursuzluk_sayisi"] else "Gün içinde kısa huzursuzluklar oldu.")
    if i["veri"]:
        s.append("İlaçların hepsi alındı." if not i["kacirilan"] else f"{i['kacirilan']} ilaç dozu alınmadı.")
    if b["onay_bekleyen"]["toplam"]:
        s.append(f"Onayınızı bekleyen {b['onay_bekleyen']['toplam']} anı var.")
    return " ".join(s[:4])


# ---------------------------------------------------------------- raporlar

def _save(pid: str, now: datetime, kind: str, start: str, end: str, rapor: dict) -> str:
    return db.insert("reports", {"patient_id": pid, "kind": kind, "period_start": start, "period_end": end,
                                 "content": json.dumps(rapor, ensure_ascii=False),
                                 "created_at": now.isoformat(timespec="seconds")})


def build_daily_family(pid: str, now: datetime, date: str | None = None) -> dict:
    date = date or now.date().isoformat()
    b = {
        "hafiza": hafiza_bolumu(pid, now, date),
        "ruh_hali": ruh_hali_bolumu(pid, now, date),
        "ilaclar": ilac_bolumu(pid, now, date),
        "saglik": saglik_bolumu(pid, now, date),
        "konum": konum_bolumu(pid, now, date),
        "onay_bekleyen": onay_bolumu(pid),
        "degisiklikler": degisiklik_bolumu(pid, now, date),
    }
    ps = _pseudonym(pid)
    rapor = {"tur": "gunluk_aile", "tarih": date, "hasta": ps, "ozet": _ozet(ps, b), **b,
             "yarin_icin": yarin_onerileri(pid, now, b)}
    return rapor


def create_daily_family(pid: str, now: datetime, date: str | None = None) -> tuple[str, dict]:
    rapor = build_daily_family(pid, now, date)
    return _save(pid, now, "daily_family", rapor["tarih"], rapor["tarih"], rapor), rapor


def _trend(vals: list[float | None], ad: str, birim: str = "", azalan_iyi: bool = True) -> str:
    xs = [v for v in vals if v is not None]
    if len(xs) < 4:
        return f"{ad}: {VERI_YOK}."
    k = len(xs) // 2
    a, b = sum(xs[:k]) / k, sum(xs[k:]) / (len(xs) - k)
    if a == 0 and b == 0:
        return f"{ad}: bu hafta hiç görülmedi."
    ref = max(abs(a), 1e-9)
    ch = (b - a) / ref
    if abs(ch) < 0.15:
        return f"{ad} hafta boyunca benzer seyretti (ortalama {sum(xs)/len(xs):.1f}{birim})."
    return f"{ad} haftanın ikinci yarısında {'arttı' if ch > 0 else 'azaldı'} ({a:.1f}{birim} → {b:.1f}{birim})."


def build_weekly(pid: str, now: datetime) -> dict:
    gunler = []
    for i in range(6, -1, -1):
        d = metrics._day_values(pid, _day(now, i))
        gunler.append({k: v for k, v in d.items() if k != "_var"} | {"veri": d["_var"]})
    ilac = []
    toplam_alinan = toplam_kac = 0
    for i in range(6, -1, -1):
        dd = _day(now, i)
        x = ilac_bolumu(pid, now, dd)
        if not _gun_verisi_var(pid, now, dd):
            x = {**x, "alinan": 0, "kacirilan": 0}
        toplam_alinan += x["alinan"]
        toplam_kac += x["kacirilan"]
        ilac.append({"tarih": dd, "alinan": x["alinan"], "kacirilan": x["kacirilan"]})
    for g, x in zip(gunler, ilac):
        g["kacirilan_doz"] = x["kacirilan"]
    col = lambda k: [g[k] if g["veri"] else None for g in gunler]
    cumleler = [
        _trend(col("tekrar_soru"), "Tekrar eden soru sayısı"),
        _trend(col("huzursuzluk"), "Huzursuzluk"),
        _trend(col("hatirlama_orani"), "Hatırlama oranı", azalan_iyi=False),
        _trend([(u / 60 if u else None) for u in col("uyku_dk")], "Uyku süresi", " sa", azalan_iyi=False),
        _trend(col("nabiz"), "Ortalama nabız", " atım"),
        (f"Bu hafta {toplam_kac} ilaç dozu alınmadı." if toplam_kac else "Bu hafta kaçırılan ilaç dozu olmadı.")
        if toplam_alinan + toplam_kac else f"İlaç: {VERI_YOK}.",
    ]
    ps = _pseudonym(pid)
    return {"tur": "haftalik", "baslangic": _day(now, 6), "bitis": _day(now), "hasta": ps,
            "gunler": gunler, "ilac": {"alinan": toplam_alinan, "kacirilan": toplam_kac, "gunluk": ilac},
            "egilimler": cumleler, "ozet": f"{ps} için son 7 günün özeti: " + " ".join(cumleler[:2])}


def create_weekly(pid: str, now: datetime) -> tuple[str, dict]:
    rapor = build_weekly(pid, now)
    return _save(pid, now, "weekly", rapor["baslangic"], rapor["bitis"], rapor), rapor


def build_doctor(pid: str, now: datetime, days: int = 14) -> dict:
    days = max(1, min(int(days), 90))
    start, end = _day(now, days - 1), _next(_day(now))
    obs = db.query("SELECT kind, severity, note, source, ts FROM observations WHERE patient_id=? AND ts>=? AND ts<?",
                   (pid, start, end))
    rec = db.query("SELECT outcome, topic FROM recall_events WHERE patient_id=? AND ts>=? AND ts<?", (pid, start, end))
    cnt = lambda o: sum(1 for r in rec if r["outcome"] == o)
    n_obs = lambda k: sum(1 for o in obs if o["kind"] == k)
    good, bad = cnt("remembered"), cnt("forgot") + cnt("confused")
    sikliklar = {
        "tekrar_eden_soru": cnt("repeated_question") + n_obs("repeat_question"),
        "unutma": cnt("forgot"), "karisiklik": cnt("confused"),
        "huzursuzluk": n_obs("agitation"), "kaybolma_dolasma": n_obs("wandering"),
        "gunluk_ortalama_tekrar_soru": round((cnt("repeated_question") + n_obs("repeat_question")) / days, 1),
        "hatirlama_orani": round(good / (good + bad), 2) if good + bad else None,
    }
    top = {}
    for r in rec:
        if r["outcome"] in ("forgot", "repeated_question", "confused"):
            top[r["topic"]] = top.get(r["topic"], 0) + 1
    en_cok = [{"konu": k, "sayi": v} for k, v in sorted(top.items(), key=lambda x: -x[1])[:5]]
    sl = db.one("SELECT AVG(minutes) m, AVG(awakenings) a, COUNT(*) n FROM sleep_sessions "
                "WHERE patient_id=? AND date>=? AND date<?", (pid, start, end))
    hr = db.one("SELECT AVG(heart_rate) a FROM vitals WHERE patient_id=? AND ts>=? AND ts<? AND heart_rate IS NOT NULL",
                (pid, start, end))
    uyku = ({"ortalama_saat": round(sl["m"] / 60, 1), "ortalama_uyanma": round(sl["a"] or 0, 1), "gun": sl["n"]}
            if sl and sl["n"] else VERI_YOK)
    alinan = kac = 0
    for i in range(days):
        x = ilac_bolumu(pid, now, _day(now, i))
        if not _gun_verisi_var(pid, now, _day(now, i)):
            continue
        alinan += x["alinan"]
        kac += x["kacirilan"]
    uyum = {"alinan": alinan, "kacirilan": kac, "uyum_yuzdesi": round(100 * alinan / (alinan + kac)) if alinan + kac else None}
    rw = metrics.risk_window(pid, now)
    ch = metrics.detect_changes(pid, now)
    aile = [{"tarih": o["ts"][:10], "tur": o["kind"], "not": o["note"]} for o in obs
            if o["source"] == "family" and o["note"]][-10:]
    ps = _pseudonym(pid)
    cumle = [f"Son {days} günde günlük ortalama {sikliklar['gunluk_ortalama_tekrar_soru']} tekrar eden soru, "
             f"toplam {sikliklar['huzursuzluk']} huzursuzluk gözlemi kaydedildi.",
             f"Zorlanmanın en sık görüldüğü aralık {rw['baslangic']}–{rw['bitis']}."]
    if uyum["uyum_yuzdesi"] is not None:
        cumle.append(f"İlaç uyumu yaklaşık %{uyum['uyum_yuzdesi']}.")
    if ch["degisiklikler"]:
        cumle.append("Son günlerde kişisel normalden sapmalar var; ayrıntılar aşağıda.")
    return {"tur": "doktor_ozeti", "hasta": ps, "baslangic": _day(now, days - 1), "bitis": _day(now), "gun_sayisi": days,
            "ozet": " ".join(cumle), "siklik": sikliklar, "en_sik_konular": en_cok, "risk_penceresi": rw,
            "uyku": uyku, "ortalama_nabiz": round(hr["a"], 1) if hr and hr["a"] else VERI_YOK,
            "ilac_uyumu": uyum, "dikkat_ceken_degisiklikler": ch["degisiklikler"], "aile_notlari": aile,
            "uyari": DISCLAIMER}


def create_doctor(pid: str, now: datetime, days: int = 14) -> tuple[str, dict]:
    rapor = build_doctor(pid, now, days)
    return _save(pid, now, "doctor", rapor["baslangic"], rapor["bitis"], rapor), rapor
