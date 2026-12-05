"""Analiz hesaplari: saf fonksiyonlar (patient_id ve now acik verilir).

rapor sunucusu ve ajanlar dogrudan import edebilir.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from myosa.common import db, kaynak

MIN_GUN = 7
MIN_STD = {"tekrar_soru": 0.7, "huzursuzluk": 0.7, "nabiz": 4.0, "uyku_dk": 40.0, "hatirlama_orani": 0.12}
ETIKET = {"tekrar_soru": "Tekrar eden soru", "huzursuzluk": "Huzursuzluk", "nabiz": "Ortalama nabız",
          "uyku_dk": "Uyku süresi", "hatirlama_orani": "Hatırlama oranı"}
VARSAYILAN_PENCERE = ("16:00", "20:00")     # hasta kaydi okunamazsa


def genel_pencere() -> tuple[str, str]:
    """Genel varsayim penceresi: hastanin gun_batimi_bas / gun_batimi_bit alanlari (varsayilan 16:00-20:00)."""
    h = kaynak.hasta() or {}
    return (h.get("gun_batimi_bas") or VARSAYILAN_PENCERE[0], h.get("gun_batimi_bit") or VARSAYILAN_PENCERE[1])


def _d(now: datetime, back: int = 0) -> str:
    return (now.date() - timedelta(days=back)).isoformat()


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def _std(xs):
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def _next_day(date: str) -> str:
    return (datetime.fromisoformat(date).date() + timedelta(days=1)).isoformat()


class Veri:
    """[bas_tarih, bit_ts) araligindaki ham olcumler: dort sorguyla bir kez yuklenir, gun/saat hesaplari Python'da."""

    def __init__(self, pid: str, bas: str, bit: str):
        self.bas, self.bit = bas[:10], bit
        self.obs = db.query("SELECT ts, kind, severity FROM observations WHERE patient_id=? AND ts>=? AND ts<?",
                            (pid, self.bas, bit))
        self.rec = db.query("SELECT ts, outcome FROM recall_events WHERE patient_id=? AND ts>=? AND ts<?",
                            (pid, self.bas, bit))
        self.vit = db.query("SELECT ts, heart_rate, steps FROM vitals WHERE patient_id=? AND ts>=? AND ts<?",
                            (pid, self.bas, bit))
        self.sleep = db.query("SELECT date, minutes, awakenings FROM sleep_sessions WHERE patient_id=? AND date>=? AND date<=?",
                              (pid, self.bas, bit[:10]))

    @staticmethod
    def _aralik(rows, bas, bit):
        return [r for r in rows if bas <= r["ts"] < bit]

    def obs_in(self, bas, bit, kinds=None):
        return [r for r in self._aralik(self.obs, bas, bit) if kinds is None or r["kind"] in kinds]

    def rec_in(self, bas, bit):
        return self._aralik(self.rec, bas, bit)

    def vit_in(self, bas, bit):
        return self._aralik(self.vit, bas, bit)


def _veri(pid: str, now: datetime, days: int = 21) -> Veri:
    """Son `days` gun + bugun (simdiye kadar)."""
    return Veri(pid, _d(now, days), (now + timedelta(seconds=1)).isoformat(timespec="seconds"))


def _gun(v: Veri, date: str, end_ts: str | None = None) -> dict:
    """Tek gunun olculeri (hesaplama). end_ts verilirse gun o ana kadar kesilir (bugun icin)."""
    start, end = date, end_ts or _next_day(date)
    obs = v.obs_in(start, end)
    rec = v.rec_in(start, end)
    agit = sum(1 for o in obs if o["kind"] == "agitation")
    rep = sum(1 for o in obs if o["kind"] == "repeat_question") + sum(1 for r in rec if r["outcome"] == "repeated_question")
    vit = v.vit_in(start, end)
    hr = [r["heart_rate"] for r in vit if r["heart_rate"] is not None]
    st = [r["steps"] for r in vit if r["steps"] is not None]
    sl = [r for r in v.sleep if str(r["date"])[:10] == date]
    sl_m = [r["minutes"] for r in sl if r["minutes"] is not None]
    sl_a = [r["awakenings"] for r in sl if r["awakenings"] is not None]
    good = sum(1 for r in rec if r["outcome"] == "remembered")
    bad = sum(1 for r in rec if r["outcome"] in ("forgot", "confused"))
    return {
        "tarih": date,
        "huzursuzluk": agit,
        "tekrar_soru": rep,
        "nabiz": round(_mean(hr), 1) if hr else None,
        "adim": sum(st) if st else None,
        "uyku_dk": sum(sl_m) if sl_m else None,
        "uyanma": sum(sl_a) if sl_a else None,
        "hatirlama_orani": round(good / (good + bad), 3) if (good + bad) else None,
        "_var": bool(obs or rec or hr or sl_m),
    }


def _day_values(pid: str, date: str, end_ts: str | None = None) -> dict:
    """Tek gunun olculeri (rapor sunucusu da kullanir). Dort sorgu."""
    bit = end_ts or _next_day(date)
    return _gun(Veri(pid, date, max(bit, _next_day(date))), date, end_ts)


def _hist(v: Veri, now: datetime, days: int = 21) -> list[dict]:
    out = []
    for i in range(1, days + 1):
        x = _gun(v, _d(now, i))
        if x["_var"]:
            out.append(x)
    return out


def history(pid: str, now: datetime, days: int = 21) -> list[dict]:
    """Bugun haric son `days` gunun gunluk degerleri (veri olmayan gunler atlanir)."""
    return _hist(_veri(pid, now, days), now, days)


def data_days(pid: str, now: datetime, days: int = 21) -> int:
    return len(history(pid, now, days))


def _baseline(h: list[dict]) -> dict:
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


def get_baseline(pid: str, now: datetime, days: int = 21) -> dict:
    return _baseline(history(pid, now, days))


def _hourly(v: Veri, now: datetime, days: int = 21) -> dict:
    start, end = _d(now, days), _d(now)
    counts = [0] * 24
    for o in v.obs_in(start, end, {"agitation", "repeat_question"}):
        counts[int(o["ts"][11:13])] += 1
    for r in v.rec_in(start, end):
        if r["outcome"] in ("repeated_question", "confused"):
            counts[int(r["ts"][11:13])] += 1
    total = sum(counts)
    return {"saatler": [{"saat": h, "sayi": counts[h], "oran": round(counts[h] / total, 3) if total else 0.0}
                        for h in range(24)],
            "toplam": total, "veri_gunu": len(_hist(v, now, days))}


def hourly_pattern(pid: str, now: datetime, days: int = 21) -> dict:
    return _hourly(_veri(pid, now, days), now, days)


def _risk_window(v: Veri, now: datetime) -> dict:
    pat = _hourly(v, now)
    n, total = pat["veri_gunu"], pat["toplam"]
    if n < MIN_GUN or total == 0:
        bas, bit = genel_pencere()
        return {"baslangic": bas, "bitis": bit, "kaynak": "genel_varsayim", "guven": 0.3}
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


def risk_window(pid: str, now: datetime) -> dict:
    return _risk_window(_veri(pid, now), now)


def _resting(v: Veri, now: datetime, days: int = 21) -> float | None:
    hr = sorted(r["heart_rate"] for r in v.vit_in(_d(now, days), now.isoformat(timespec="seconds"))
                if r["heart_rate"] is not None)
    if len(hr) < 5:
        return None
    low = hr[:max(1, len(hr) // 5)]
    return round(_mean(low), 1)


def resting_hr(pid: str, now: datetime, days: int = 21) -> float | None:
    """Kisisel dinlenme nabzi: son N gunun en dusuk %20'lik nabizlarinin ortalamasi."""
    start, end = _d(now, days), now.isoformat(timespec="seconds")
    rows = db.query("SELECT heart_rate FROM vitals WHERE patient_id=? AND ts>=? AND ts<? AND heart_rate IS NOT NULL",
                    (pid, start, end))
    hr = sorted(r["heart_rate"] for r in rows)
    if len(hr) < 5:
        return None
    return round(_mean(hr[:max(1, len(hr) // 5)]), 1)


def _detect(v: Veri, now: datetime) -> dict:
    h = _hist(v, now)
    base = _baseline(h)
    today = _gun(v, _d(now), now.isoformat(timespec="seconds"))
    if base["kaynak"] != "kisisel_veri":
        return {"kaynak": base["kaynak"], "guven": base["guven"], "degisiklikler": [],
                "aciklama": "Kişisel normal için yeterli veri yok."}
    # Sayim olculeri gunun ayni saatine kadar kesilerek kiyaslanir (bugun henuz bitmedi).
    hhmmss = now.strftime("T%H:%M:%S")
    cut = [_gun(v, x["tarih"], x["tarih"] + hhmmss) for x in h]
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


def detect_changes(pid: str, now: datetime) -> dict:
    return _detect(_veri(pid, now), now)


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
    v = _veri(pid, now, days)
    n = len(_hist(v, now, days))
    if n < MIN_GUN:
        return {"kaynak": "genel_varsayim", "guven": 0.3,
                "saatler": [{"saat": "10:00", "skor": 0.8}, {"saat": "11:00", "skor": 0.8}, {"saat": "09:00", "skor": 0.7}],
                "aciklama": "Genel varsayım: sabah ve öğleden önce daha dinç olunur."}
    start, end = _d(now, days), _d(now)
    agit_days = [set() for _ in range(24)]
    for o in v.obs_in(start, end, {"agitation"}):
        agit_days[int(o["ts"][11:13])].add(o["ts"][:10])
    good, tot = [0] * 24, [0] * 24
    for r in v.rec_in(start, end):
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
    d0 = datetime.fromisoformat(date)
    v = Veri(pid, (d0 - timedelta(days=7)).date().isoformat(), _next_day(date))
    today = _gun(v, date)
    prev = [_gun(v, (d0 - timedelta(days=i)).date().isoformat()) for i in range(1, 8)]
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
    v = _veri(pid, now)
    w = _risk_window(v, now)
    gerekce, score = [], 0.0
    nowm = now.hour * 60 + now.minute
    a, b = _minutes(w["baslangic"]), _minutes(w["bitis"])
    if a <= nowm < b:
        score += 0.4
        gerekce.append(f"Şu an akşam risk penceresinde ({w['baslangic']}–{w['bitis']}).")
    elif 0 < a - nowm <= 90:
        score += 0.25 * (1 - (a - nowm) / 90) + 0.1
        gerekce.append(f"Risk penceresi ({w['baslangic']}) yaklaşıyor.")
    ch = _detect(v, now)
    for c in ch["degisiklikler"]:
        bad = (c["alan"] in ("tekrar_soru", "huzursuzluk", "nabiz") and c["z"] > 0) or (c["alan"] in ("uyku_dk", "hatirlama_orani") and c["z"] < 0)
        if bad:
            score += 0.15
            gerekce.append(c["yorum"])
    score = min(score, 0.7) if score else 0.0
    # son nabiz bilgisi vitals tablosundan gelir (ai.vitals)
    son_bas = (now - timedelta(hours=1)).isoformat(timespec="seconds")
    simdi = now.isoformat(timespec="seconds")
    olc = sorted((r for r in v.vit if r["heart_rate"] is not None and son_bas < r["ts"] <= simdi), key=lambda r: r["ts"])
    hr = [r["heart_rate"] for r in olc]
    rest = _resting(v, now)
    if hr and rest:
        el = _mean(hr) - rest
        if el >= 10:
            score += 0.3 if el >= 20 else 0.15
            gerekce.append(f"Son bir saatte nabız dinlenme düzeyinin ~{el:.0f} atım üzerinde.")
    score = round(min(1.0, score), 2)
    if not gerekce:
        gerekce.append("Belirgin bir risk işareti yok.")
    seviye = "yuksek" if score >= 0.65 else "orta" if score >= 0.35 else "dusuk"
    return {"risk": score, "seviye": seviye, "gerekceler": gerekce, "risk_penceresi": w,
            "son_nabiz": ({"deger": olc[-1]["heart_rate"], "zaman": olc[-1]["ts"]} if olc else None)}
