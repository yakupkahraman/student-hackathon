"""Analiz hesaplari: saf fonksiyonlar (patient_id ve now acik verilir).

rapor sunucusu ve ajanlar dogrudan import edebilir.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from myosa.common import db

GENEL_PENCERE = ("16:00", "20:00")
MIN_GUN = 7
MIN_STD = {"tekrar_soru": 0.7, "huzursuzluk": 0.7, "nabiz": 4.0, "uyku_dk": 40.0, "hatirlama_orani": 0.12}
ETIKET = {"tekrar_soru": "Tekrar eden soru", "huzursuzluk": "Huzursuzluk", "nabiz": "Ortalama nabız",
          "uyku_dk": "Uyku süresi", "hatirlama_orani": "Hatırlama oranı"}


def _d(now: datetime, back: int = 0) -> str:
    return (now.date() - timedelta(days=back)).isoformat()


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def _std(xs):
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def _obs(pid, start, end, kinds=None):
    rows = db.query("SELECT ts, kind, severity FROM observations WHERE patient_id=? AND ts>=? AND ts<?",
                    (pid, start, end))
    return [r for r in rows if kinds is None or r["kind"] in kinds]


def _recalls(pid, start, end):
    return db.query("SELECT ts, outcome FROM recall_events WHERE patient_id=? AND ts>=? AND ts<?", (pid, start, end))


def _day_values(pid: str, date: str, end_ts: str | None = None) -> dict:
    """Tek gunun olculeri. end_ts verilirse gun o ana kadar kesilir (bugun icin)."""
    start, end = date, end_ts or _next_day(date)
    obs = _obs(pid, start, end)
    rec = _recalls(pid, start, end)
    agit = sum(1 for o in obs if o["kind"] == "agitation")
    rep = sum(1 for o in obs if o["kind"] == "repeat_question") + sum(1 for r in rec if r["outcome"] == "repeated_question")
    hr = [r["heart_rate"] for r in db.query(
        "SELECT heart_rate FROM vitals WHERE patient_id=? AND ts>=? AND ts<? AND heart_rate IS NOT NULL", (pid, start, end))]
    steps = db.one("SELECT SUM(steps) s FROM vitals WHERE patient_id=? AND ts>=? AND ts<?", (pid, start, end))
    sl = db.one("SELECT SUM(minutes) m, SUM(awakenings) a FROM sleep_sessions WHERE patient_id=? AND date=?", (pid, date))
    good = sum(1 for r in rec if r["outcome"] == "remembered")
    bad = sum(1 for r in rec if r["outcome"] in ("forgot", "confused"))
    return {
        "tarih": date,
        "huzursuzluk": agit,
        "tekrar_soru": rep,
        "nabiz": round(_mean(hr), 1) if hr else None,
        "adim": steps["s"] if steps and steps["s"] is not None else None,
        "uyku_dk": sl["m"] if sl and sl["m"] is not None else None,
        "uyanma": sl["a"] if sl and sl["a"] is not None else None,
        "hatirlama_orani": round(good / (good + bad), 3) if (good + bad) else None,
        "_var": bool(obs or rec or hr or (sl and sl["m"] is not None)),
    }


def _next_day(date: str) -> str:
    return (datetime.fromisoformat(date).date() + timedelta(days=1)).isoformat()


def history(pid: str, now: datetime, days: int = 21) -> list[dict]:
    """Bugun haric son `days` gunun gunluk degerleri (veri olmayan gunler atlanir)."""
    out = []
    for i in range(1, days + 1):
        v = _day_values(pid, _d(now, i))
        if v["_var"]:
            out.append(v)
    return out


def data_days(pid: str, now: datetime, days: int = 21) -> int:
    return len(history(pid, now, days))


def get_baseline(pid: str, now: datetime, days: int = 21) -> dict:
    h = history(pid, now, days)
    n = len(h)
    if n < MIN_GUN:
        return {"kaynak": "genel_varsayim", "guven": 0.3, "veri_gunu": n,
                "ortalamalar": {"huzursuzluk": 1.0, "tekrar_soru": 2.0, "nabiz": 72.0, "adim": 3000,
                                "uyku_dk": 420.0, "hatirlama_orani": 0.7},
                "sapma": {}, "aciklama": "Yeterli veri yok (7 günden az); genel varsayımlar kullanıldı."}
    ort, sap = {}, {}
    for k in ("huzursuzluk", "tekrar_soru", "nabiz", "adim", "uyku_dk", "hatirlama_orani"):
        xs = [x[k] for x in h if x[k] is not None]
        ort[k] = round(_mean(xs), 2) if xs else None
        sap[k] = round(_std(xs), 2) if xs else None
    return {"kaynak": "kisisel_veri", "guven": round(min(0.9, n / 30 + 0.2), 2), "veri_gunu": n,
            "ortalamalar": ort, "sapma": sap}


def hourly_pattern(pid: str, now: datetime, days: int = 21) -> dict:
    start, end = _d(now, days), _d(now)
    counts = [0] * 24
    for o in _obs(pid, start, end, {"agitation", "repeat_question"}):
        counts[int(o["ts"][11:13])] += 1
    for r in _recalls(pid, start, end):
        if r["outcome"] in ("repeated_question", "confused"):
            counts[int(r["ts"][11:13])] += 1
    total = sum(counts)
    return {"saatler": [{"saat": h, "sayi": counts[h], "oran": round(counts[h] / total, 3) if total else 0.0}
                        for h in range(24)],
            "toplam": total, "veri_gunu": data_days(pid, now, days)}


def risk_window(pid: str, now: datetime) -> dict:
    n = data_days(pid, now)
    pat = hourly_pattern(pid, now)
    total = pat["toplam"]
    if n < MIN_GUN or total == 0:
        return {"baslangic": GENEL_PENCERE[0], "bitis": GENEL_PENCERE[1], "kaynak": "genel_varsayim", "guven": 0.3}
    c = [x["sayi"] for x in pat["saatler"]]
    best, best_h = -1, 0
    for h in range(0, 21):  # 4 saatlik blok en gec 20:00-24:00
        s = sum(c[h:h + 4])
        if s > best:
            best, best_h = s, h
    # blok kenarlarindaki bos saatleri kirp
    a, b = best_h, best_h + 4
    while a < b - 1 and c[a] == 0:
        a += 1
    while b > a + 1 and c[b - 1] == 0:
        b -= 1
    if b - a < 4:  # kisa kalirsa 4 saate tamamla (once sona, sonra basa)
        while b - a < 4 and b < 24:
            b += 1
        while b - a < 4 and a > 0:
            a -= 1
    return {"baslangic": f"{a:02d}:00", "bitis": f"{b:02d}:00",
            "kaynak": "kisisel_veri", "guven": round(min(0.9, n / 30 + 0.2), 2)}


def resting_hr(pid: str, now: datetime, days: int = 21) -> float | None:
    """Kisisel dinlenme nabzi: son N gunun en dusuk %20'lik nabizlarinin ortalamasi."""
    hr = sorted(r["heart_rate"] for r in db.query(
        "SELECT heart_rate FROM vitals WHERE patient_id=? AND ts>=? AND ts<? AND heart_rate IS NOT NULL",
        (pid, _d(now, days), now.isoformat(timespec="seconds"))))
    if len(hr) < 5:
        return None
    low = hr[:max(1, len(hr) // 5)]
    return round(_mean(low), 1)


def detect_changes(pid: str, now: datetime) -> dict:
    base = get_baseline(pid, now)
    today = _day_values(pid, _d(now), now.isoformat(timespec="seconds"))
    if base["kaynak"] != "kisisel_veri":
        return {"kaynak": base["kaynak"], "guven": base["guven"], "degisiklikler": [],
                "aciklama": "Kişisel normal için yeterli veri yok."}
    # Sayim olculeri gunun ayni saatine kadar kesilerek kiyaslanir (bugun henuz bitmedi).
    hhmmss = now.strftime("T%H:%M:%S")
    cut = [_day_values(pid, x["tarih"], x["tarih"] + hhmmss) for x in history(pid, now)]
    out = []
    for k in ("tekrar_soru", "huzursuzluk", "nabiz", "uyku_dk", "hatirlama_orani"):
        val, m, sd0 = today[k], base["ortalamalar"][k], base["sapma"][k]
        if k in ("tekrar_soru", "huzursuzluk"):
            xs = [c[k] for c in cut]
            m, sd0 = _mean(xs), _std(xs)
        if val is None or m is None:
            continue
        sd = max(sd0 or 0.0, MIN_STD[k])
        z = (val - m) / sd
        if abs(z) < 1.5:
            continue
        out.append({"alan": k, "bugun": val, "normal": m, "z": round(z, 2), "yorum": _yorum(k, z, val, m)})
    out.sort(key=lambda x: -abs(x["z"]))
    return {"kaynak": "kisisel_veri", "guven": base["guven"], "degisiklikler": out}


def _yorum(k, z, val, m):
    up = z > 0
    if k == "tekrar_soru":
        return f"Bugün aynı soruyu {int(val)} kez sordu (normali ~{m:.0f}); belirgin artış." if up else "Tekrar eden soru normalden az."
    if k == "huzursuzluk":
        return f"Huzursuzluk {int(val)} kez görüldü (normali ~{m:.0f}); bugün daha gergin." if up else "Bugün normalden daha sakin."
    if k == "nabiz":
        return f"Ortalama nabız {val:.0f} (normali ~{m:.0f}); olağandan yüksek." if up else f"Ortalama nabız {val:.0f}, normalden düşük."
    if k == "uyku_dk":
        return f"Dün gece {val/60:.1f} saat uyudu (normali ~{m/60:.1f} saat); az uyku." if not up else f"Dün gece normalden uzun uyudu ({val/60:.1f} saat)."
    return f"Hatırlama oranı %{val*100:.0f} (normali %{m*100:.0f}); hatırlamada düşüş." if not up else "Hatırlama oranı normalden iyi."


def good_window(pid: str, now: datetime, days: int = 21) -> dict:
    """Hatirlatma icin iyi saatler: skor = cevap orani x (1 - huzursuzluk olasiligi)."""
    n = data_days(pid, now, days)
    if n < MIN_GUN:
        return {"kaynak": "genel_varsayim", "guven": 0.3,
                "saatler": [{"saat": "10:00", "skor": 0.8}, {"saat": "11:00", "skor": 0.8}, {"saat": "09:00", "skor": 0.7}],
                "aciklama": "Genel varsayım: sabah ve öğleden önce daha dinç olunur."}
    start, end = _d(now, days), _d(now)
    agit_days = [set() for _ in range(24)]
    for o in _obs(pid, start, end, {"agitation"}):
        agit_days[int(o["ts"][11:13])].add(o["ts"][:10])
    good, tot = [0] * 24, [0] * 24
    for r in _recalls(pid, start, end):
        h = int(r["ts"][11:13])
        tot[h] += 1
        good[h] += r["outcome"] == "remembered"
    # cevap orani proxy: hatirlatma bildirimlerine tepki yoksa hatirlama orani, o da yoksa 0.6
    rows = []
    for h in range(7, 22):
        resp = good[h] / tot[h] if tot[h] >= 2 else 0.6
        p = len(agit_days[h]) / max(n, 1)
        rows.append({"saat": f"{h:02d}:00", "skor": round(resp * (1 - p), 3), "cevap_orani": round(resp, 2),
                     "huzursuzluk_olasiligi": round(p, 2)})
    rows.sort(key=lambda x: -x["skor"])
    return {"kaynak": "kisisel_veri", "guven": round(min(0.9, n / 30 + 0.2), 2), "saatler": rows[:3]}


def daily_cognition(pid: str, now: datetime, date: str | None = None) -> dict:
    date = date or _d(now)
    today = _day_values(pid, date)
    prev = [_day_values(pid, (datetime.fromisoformat(date) - timedelta(days=i)).date().isoformat()) for i in range(1, 8)]
    rates = [p["hatirlama_orani"] for p in prev if p["hatirlama_orani"] is not None]
    reps = [p["tekrar_soru"] for p in prev if p["_var"]]
    ra, rp = (_mean(rates) if rates else None), (_mean(reps) if reps else None)
    note = "Karşılaştırma için yeterli veri yok."
    if ra is not None and today["hatirlama_orani"] is not None:
        d = today["hatirlama_orani"] - ra
        note = "Hatırlama son haftaya göre " + ("benzer." if abs(d) < 0.1 else "daha iyi." if d > 0 else "daha zayıf.")
    return {"tarih": date, "hatirlama_orani": today["hatirlama_orani"], "tekrar_soru": today["tekrar_soru"],
            "hafta_ort_hatirlama_orani": round(ra, 3) if ra is not None else None,
            "hafta_ort_tekrar_soru": round(rp, 2) if rp is not None else None, "yorum": note}


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def current_risk(pid: str, now: datetime) -> dict:
    w = risk_window(pid, now)
    gerekce, score = [], 0.0
    nowm = now.hour * 60 + now.minute
    a, b = _minutes(w["baslangic"]), _minutes(w["bitis"])
    if a <= nowm < b:
        score += 0.4
        gerekce.append(f"Şu an akşam risk penceresinde ({w['baslangic']}–{w['bitis']}).")
    elif 0 < a - nowm <= 90:
        score += 0.25 * (1 - (a - nowm) / 90) + 0.1
        gerekce.append(f"Risk penceresi ({w['baslangic']}) yaklaşıyor.")
    ch = detect_changes(pid, now)
    for c in ch["degisiklikler"]:
        bad = (c["alan"] in ("tekrar_soru", "huzursuzluk", "nabiz") and c["z"] > 0) or (c["alan"] in ("uyku_dk", "hatirlama_orani") and c["z"] < 0)
        if bad:
            score += 0.15
            gerekce.append(c["yorum"])
    score = min(score, 0.7) if score else 0.0
    hr = [r["heart_rate"] for r in db.query(
        "SELECT heart_rate FROM vitals WHERE patient_id=? AND ts>? AND ts<=? AND heart_rate IS NOT NULL",
        (pid, (now - timedelta(hours=1)).isoformat(timespec="seconds"), now.isoformat(timespec="seconds")))]
    rest = resting_hr(pid, now)
    if hr and rest:
        el = _mean(hr) - rest
        if el >= 10:
            score += 0.3 if el >= 20 else 0.15
            gerekce.append(f"Son bir saatte nabız dinlenme düzeyinin ~{el:.0f} atım üzerinde.")
    score = round(min(1.0, score), 2)
    if not gerekce:
        gerekce.append("Belirgin bir risk işareti yok.")
    seviye = "yuksek" if score >= 0.65 else "orta" if score >= 0.35 else "dusuk"
    return {"risk": score, "seviye": seviye, "gerekceler": gerekce, "risk_penceresi": w}
