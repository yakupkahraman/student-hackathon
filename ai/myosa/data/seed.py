"""AI servisinin IC tablolari (ai semasi) icin demo verisi.

    python -m myosa.data.seed                  # SQLite: init_schema + ortak demo hasta + seed_ai
    python -m myosa.data.seed --yalnizca-ai    # yalnizca seed_ai (hasta public tablolarda zaten var)
    seed_ai(hasta_id=HASTA_ID, days=21, research_patients=20)

``seed_ai`` yalnizca ``ai`` tablolarina yazar; public tablolara (hastalar, ilac, konum...) ASLA dokunmaz.
Public demo verisi: Supabase'de supabase/seed.sql, SQLite'ta myosa/data/ortak_demo.py.
Idempotenttir: once bu hastanin ai satirlarini ve kohortu (``KOHORT_ONEK`` kimlik oneki) siler.
Toplu yazim: tablo basina satirlar gruplanir (``toplu_ekle``), Supabase'de az sayida HTTP istegi gider.
"""
import argparse
import random
from datetime import datetime, timedelta

from myosa.common import config, db, embedding, kaynak, session
from myosa.data.guidance import GUIDANCE_KOLONLAR, guidance_satirlari
from myosa.data.ortak_demo import HASTA_ID
from myosa.data.toplu import toplu_ekle
from myosa.mcp_servers.hafiza.kisiler import kisileri_esitle

KOHORT_ONEK = "kohort-"
RNG_TOHUM = 20261205

HASTA_TABLOLARI = ["strategy_outcomes", "strategies", "sleep_sessions", "vitals", "observations", "recall_events",
                   "reminders", "messages", "memories", "persons"]
KOHORT_TABLOLARI = ["strategy_outcomes", "strategies", "sleep_sessions", "vitals", "observations", "recall_events",
                    "research_consent"]

KOLONLAR = {
    "memories": ["id", "patient_id", "kind", "content", "person_id", "place_name", "occurred_at", "status", "source",
                 "conflict_with", "created_by_agent", "conversation_id", "embedding", "created_at", "reviewed_at",
                 "reviewed_by", "superseded_by"],
    "recall_events": ["id", "patient_id", "ts", "topic", "outcome", "detail", "conversation_id"],
    "observations": ["id", "patient_id", "ts", "kind", "severity", "note", "source"],
    "vitals": ["id", "patient_id", "ts", "heart_rate", "steps"],
    "sleep_sessions": ["id", "patient_id", "date", "minutes", "awakenings"],
    "strategies": ["id", "patient_id", "name", "description", "tried", "succeeded"],
    "strategy_outcomes": ["id", "patient_id", "strategy_id", "ts", "worked", "note"],
    "cohort_patients": ["id", "pseudonym", "birth_year", "profile", "created_at"],
    "research_consent": ["patient_id", "consent", "consented_at"],
    "persons": ["id", "patient_id", "name", "relation", "description", "photo_ref", "status", "source", "deceased",
                "note", "created_at"],
}


class _W:
    """Tablo basina satir biriktirir; flush() cok satirli INSERT'lerle yazar."""

    def __init__(self):
        self.buf: dict[str, list[list]] = {}

    def add(self, tablo: str, **row):
        kolonlar = KOLONLAR[tablo]
        if "id" in kolonlar:
            row.setdefault("id", db.new_id())
        eksik = set(row) - set(kolonlar)
        assert not eksik, f"{tablo}: bilinmeyen kolon {eksik}"
        self.buf.setdefault(tablo, []).append([row.get(c) for c in kolonlar])
        return row.get("id")

    def flush(self) -> dict[str, int]:
        sayi = {}
        for tablo, rows in self.buf.items():
            sayi[tablo] = toplu_ekle(tablo, KOLONLAR[tablo], rows)
        self.buf = {}
        return sayi


def _iso(d, dakika: int) -> str:
    return datetime(d.year, d.month, d.day, dakika // 60, dakika % 60).isoformat(timespec="seconds")


def _emb(text: str) -> list[float]:
    return [round(x, 4) for x in embedding.embed(text)]


def _sil(hasta_id: str) -> None:
    for t in HASTA_TABLOLARI:
        db.execute(f"DELETE FROM {t} WHERE patient_id=?", (hasta_id,))
    for t in KOHORT_TABLOLARI:
        db.execute(f"DELETE FROM {t} WHERE patient_id LIKE ?", (KOHORT_ONEK + "%",))
    db.execute("DELETE FROM cohort_patients WHERE id LIKE ?", (KOHORT_ONEK + "%",))


# --- hasta --------------------------------------------------------------------------------------

TOPICS = ["Deniz'in ziyareti", "ilaç saati", "öğle yemeği", "Ahmet'in telefonu", "komşu Hatice", "bugün günlerden ne",
          "Zeynep'in pazar ziyareti", "çay saati", "kapıdaki zil"]
TEKRAR_KONULARI = TOPICS + ["Mehmet Bey'in nerede olduğu"]

ONAYLI_ANILAR = [   # (kisi, tur, icerik, yer)
    ("Ahmet", "fact", "Ahmet her akşam telefonla arar ve nasıl olduğunu sorar.", None),
    ("Ahmet", "event", "Ahmet küçükken Yıldız Parkı'nda bisiklet sürmeyi çok severdi.", "Yıldız Parkı"),
    ("Zeynep", "fact", "Zeynep pazar günleri ziyarete gelir.", None),
    ("Zeynep", "event", "Zeynep ile pazar günleri birlikte çay içilir, Zeynep kek getirir.", None),
    ("Deniz", "fact", "Deniz 8 yaşında ve ilkokula gidiyor.", None),
    ("Deniz", "event", "Deniz ile Yıldız Parkı'nda uçurtma uçurdular.", "Yıldız Parkı"),
    ("Mehmet", "event", "Mehmet Bey ile Beşiktaş çarşısında alışveriş yapmayı severlerdi.", "Beşiktaş çarşısı"),
    ("Mehmet", "event", "Mehmet Bey ile Yıldız Parkı'nda akşam yürüyüşleri yaparlardı.", "Yıldız Parkı"),
    (None, "fact", "Ayşe Hanım yıllarca terzilik yaptı; dikiş makinesi hâlâ evde duruyor.", None),
    (None, "fact", "Salı ve cumartesi sabahları Beşiktaş çarşısına alışverişe gider.", "Beşiktaş çarşısı"),
    (None, "preference", "Öğleden sonra Yıldız Parkı'nda kısa bir yürüyüş yapmayı sever.", "Yıldız Parkı"),
    (None, "preference", "Zeki Müren şarkılarını dinlemeyi çok sever.", None),
]
BEKLEYEN_ANILAR = [  # (kisi, tur, icerik, yer)
    ("Ahmet", "event", "Ahmet bu pazar Deniz'i de getireceğini söyledi.", None),
    ("Deniz", "event", "Deniz bana okuldan bir resim getirdi.", None),
    ("Hatice", "event", "Komşum Hatice bugün çay içmeye geldi.", None),
]

YONTEMLER = [   # (ad, aciklama, denenen, ise_yarayan): ilk uc ad hasta profilindeki sakinlestirenlerle ayni
    ("Zeki Müren şarkıları", "Zeki Müren şarkılarını düşük sesle açmak", 14, 12),
    ("dikiş makinesinden söz etmek", "Terzilik yıllarını ve dikiş makinesini sormak", 9, 7),
    ("torunu Deniz'in fotoğrafları", "Deniz'in fotoğraflarına birlikte bakmak", 8, 6),
    ("Çay ikramı", "Sakin bir çay molası vermek", 10, 5),
    ("Tartışmak/düzeltmek", "Yanlış söylediğini düzeltmeye çalışmak", 6, 1),
    ("Sakin ışık ve ortam", "Akşam ışıkları yakıp gürültüyü azaltmak", 2, 1),
    ("Düğme dizme", "Düğme ve kumaş sıralama gibi basit bir iş vermek", 0, 0),
]


def _huzursuzluk_dakikalari(rng: random.Random, bugun: bool, limit: int) -> list[int]:
    n = rng.randint(3, 4) if bugun else rng.randint(2, 4)
    saatler = rng.choices([17, 18, 19, 20], weights=[3, 4, 4, 3], k=n)
    mins = [h * 60 + rng.randint(0, 59) for h in saatler]
    if rng.random() < 0.15:
        mins.append(rng.choice([15, 16]) * 60 + rng.randint(0, 59))
    if bugun:   # bugun erken basladi
        mins = [m for m in mins if m <= limit] + [m for m in (16 * 60 + 20, 16 * 60 + 38) if m <= limit]
    return sorted(mins)


def _hasta_verisi(w: _W, rng: random.Random, hasta_id: str, simdi: datetime, days: int) -> None:
    bugun_t = simdi.date()
    olusturuldu = _iso(bugun_t - timedelta(days=days + 7), 10 * 60)
    inceleme = _iso(bugun_t - timedelta(days=days + 6), 12 * 60)

    # kisiler: profil kisileri esitlenmis olmali; onayi bekleyen yeni ad (Hatice) hasta kaynaklidir
    kisiler = {p["name"]: p["id"] for p in db.query("SELECT id, name FROM persons WHERE patient_id=?", (hasta_id,))}
    kisiler["Hatice"] = w.add("persons", patient_id=hasta_id, name="Hatice", relation=None, status="pending",
                              source="hasta", deceased=0, created_at=_iso(bugun_t, 9 * 60))

    zeynep_pazar = None
    for kisi, tur, icerik, yer in ONAYLI_ANILAR:
        mid = w.add("memories", patient_id=hasta_id, kind=tur, content=icerik, person_id=kisiler.get(kisi),
                    place_name=yer, status="approved", source="family", embedding=_emb(icerik),
                    created_at=olusturuldu, reviewed_at=inceleme, reviewed_by="aile")
        if icerik.startswith("Zeynep pazar günleri"):
            zeynep_pazar = mid
    for kisi, tur, icerik, yer in BEKLEYEN_ANILAR:
        w.add("memories", patient_id=hasta_id, kind=tur, content=icerik, person_id=kisiler.get(kisi), place_name=yer,
              status="pending", source="patient", created_by_agent="hasta", embedding=_emb(icerik),
              created_at=_iso(bugun_t, 11 * 60))
    celiski = "Zeynep cumartesi günleri ziyarete gelir."
    w.add("memories", patient_id=hasta_id, kind="fact", content=celiski, person_id=kisiler.get("Zeynep"),
          status="conflict", source="patient", conflict_with=zeynep_pazar, created_by_agent="hasta",
          embedding=_emb(celiski), created_at=_iso(bugun_t, 12 * 60))

    tarihler = [bugun_t - timedelta(days=i) for i in range(days, -1, -1)]   # son gun = bugun
    gezinme_gunu = bugun_t - timedelta(days=3)
    for d in tarihler:
        bugun = d == bugun_t
        limit = simdi.hour * 60 + simdi.minute if bugun else 24 * 60
        agit = _huzursuzluk_dakikalari(rng, bugun, limit)
        for m in agit:
            w.add("observations", patient_id=hasta_id, ts=_iso(d, m), kind="agitation",
                  severity=rng.choice([1, 2, 2, 3]), note="huzursuz, dolaşıyor", source=rng.choice(["family", "sensor"]))
        tekrar = [rng.randint(17 * 60, 20 * 60 + 59) if rng.random() < 0.65 else rng.randint(10 * 60, 15 * 60 + 59)
                  for _ in range(rng.randint(2, 4))]
        if bugun:
            tekrar += [rng.randint(14 * 60, 16 * 60 + 40) for _ in range(5)]
        for m in sorted(tekrar):
            if m > limit:
                continue
            w.add("observations", patient_id=hasta_id, ts=_iso(d, m), kind="repeat_question", severity=1,
                  note="aynı soruyu tekrar sordu", source="agent")
            w.add("recall_events", patient_id=hasta_id, ts=_iso(d, m), topic=rng.choice(TEKRAR_KONULARI),
                  outcome="repeated_question", detail="aynı soru tekrar edildi")
        if limit >= 10 * 60:
            w.add("observations", patient_id=hasta_id, ts=_iso(d, 10 * 60), kind="mood", severity=rng.choice([0, 1]),
                  note="sabah keyifli", source="family")
        for _ in range(6 if bugun else 5):
            ust = min(limit, 21 * 60) - 1
            if ust <= 9 * 60:
                break
            m = rng.randint(9 * 60, ust if not bugun else min(ust, 16 * 60 + 40))
            w.add("recall_events", patient_id=hasta_id, ts=_iso(d, m), topic=rng.choice(TOPICS),
                  outcome="forgot" if rng.random() < (0.4 if bugun else 0.25) else "remembered")
        w.add("sleep_sessions", patient_id=hasta_id, date=d.isoformat(),
              minutes=rng.randint(325, 355) if bugun else rng.randint(380, 440),
              awakenings=rng.randint(3, 4) if bugun else rng.randint(1, 3))
        if d == gezinme_gunu:
            w.add("observations", patient_id=hasta_id, ts=_iso(d, 18 * 60 + 20), kind="wandering", severity=3,
                  note="kapıdan çıkıp sokağa yürüdü", source="sensor")
        for m in range(7 * 60, 23 * 60 + 1, 10):   # nabiz/adim: 10 dk arayla 07:00-23:00
            if m > limit:
                break
            hr = 70 + 4 * (1 if 9 * 60 <= m <= 18 * 60 else 0) + rng.randint(-3, 3)
            if any(-20 <= m - a <= 25 for a in agit):
                hr += rng.randint(10, 16)
            if bugun and m > 16 * 60 + 15:
                hr += int((m - (16 * 60 + 15)) * 0.45)   # bugun 16:15'ten sonra yukselis
            steps = rng.randint(0, 70) if 8 * 60 <= m <= 20 * 60 else rng.randint(0, 8)
            w.add("vitals", patient_id=hasta_id, ts=_iso(d, m), heart_rate=hr, steps=steps)

    for ad, aciklama, denenen, basari in YONTEMLER:
        sid = w.add("strategies", patient_id=hasta_id, name=ad, description=aciklama, tried=denenen, succeeded=basari)
        for i in range(denenen):
            d = bugun_t - timedelta(days=rng.randint(1, days))
            w.add("strategy_outcomes", patient_id=hasta_id, strategy_id=sid, ts=_iso(d, rng.randint(17 * 60, 20 * 60)),
                  worked=1 if i < basari else 0)


# --- arastirma kohortu ----------------------------------------------------------------------------

PHENOTYPES = ["aksam"] * 6 + ["kaybolma"] * 7 + ["hafiza"] * 7
BIRTHS = ([1953, 1954, 1955, 1952, 1951] + [1947, 1946, 1949, 1945, 1948] + [1942, 1943, 1941, 1944, 1940, 1942]
          + [1937, 1938, 1936, 1939])   # 20 kisi: 70-74 (5), 75-79 (5), 80-84 (6), 85-89 (4, k<5 -> gizlenir)

STRATS = {"aksam": [("Eski şarkılar", .85), ("Çay ikramı", .6), ("Sakin ışık ve ortam", .7), ("Tartışmak/düzeltmek", .15)],
          "kaybolma": [("Birlikte yürüyüş", .8), ("Eski şarkılar", .5), ("Kapıya uyarı işareti", .65), ("Tartışmak/düzeltmek", .15)],
          "hafiza": [("Fotoğraf albümü", .8), ("Not ve hatırlatıcı kartları", .7), ("Eski şarkılar", .55), ("Tartışmak/düzeltmek", .1)]}


def _kohort(w: _W, rng: random.Random, n: int, days: int, bugun_t) -> None:
    olusturuldu = _iso(bugun_t - timedelta(days=days + 7), 10 * 60)
    riza = _iso(bugun_t - timedelta(days=days + 5), 10 * 60)
    for i in range(n):
        ph = PHENOTYPES[i % len(PHENOTYPES)]
        pid = f"{KOHORT_ONEK}{i + 1:03d}"
        w.add("cohort_patients", id=pid, pseudonym=f"R{i + 1:03d}", birth_year=BIRTHS[i % len(BIRTHS)],
              profile={"evre": rng.choice(["hafif", "orta"])}, created_at=olusturuldu)
        w.add("research_consent", patient_id=pid, consent=1, consented_at=riza)
        for d in (bugun_t - timedelta(days=k) for k in range(1, days + 1)):
            if ph == "aksam":
                for _ in range(rng.randint(2, 4)):
                    m = rng.randint(17 * 60, 21 * 60) if rng.random() < .92 else rng.randint(9 * 60, 15 * 60)
                    w.add("observations", patient_id=pid, ts=_iso(d, m), kind="agitation", severity=rng.randint(1, 3), source="family")
            elif rng.random() < (.35 if ph == "kaybolma" else .3):
                w.add("observations", patient_id=pid, ts=_iso(d, rng.randint(8 * 60, 22 * 60)), kind="agitation",
                      severity=rng.randint(1, 2), source="family")
            if ph == "kaybolma" and rng.random() < .22:
                w.add("observations", patient_id=pid, ts=_iso(d, rng.randint(10 * 60, 19 * 60)), kind="wandering",
                      severity=3, source="sensor")
            fp = .65 if ph == "hafiza" else .15
            for _ in range(4):
                w.add("recall_events", patient_id=pid, ts=_iso(d, rng.randint(9 * 60, 20 * 60)), topic=rng.choice(TOPICS),
                      outcome="forgot" if rng.random() < fp else "remembered")
            ortalama = {"aksam": 400, "kaybolma": 320, "hafiza": 400}[ph]
            w.add("sleep_sessions", patient_id=pid, date=d.isoformat(), minutes=ortalama + rng.randint(-30, 30),
                  awakenings=rng.randint(1, 4))
        for ad, p in STRATS[ph]:
            denenen = rng.randint(6, 12)
            basari = sum(rng.random() < p for _ in range(denenen))
            w.add("strategies", patient_id=pid, name=ad, tried=denenen, succeeded=basari)


# --- giris noktasi -----------------------------------------------------------------------------

def seed_ai(hasta_id: str = HASTA_ID, days: int = 21, research_patients: int = 20) -> dict:
    """Yalnizca ``ai`` tablolarini doldurur (hasta + arastirma kohortu + rehber metinleri).

    Hasta public.hastalar'da (Supabase) ya da ortak aynada (SQLite, ortak_demo.demo_ekle) onceden var olmali.
    Doner {tablo: yazilan satir sayisi}.
    """
    simdi = session.now()
    with session.oturum(hasta_id, "sistem", now=simdi):
        if kaynak.hasta() is None:
            raise RuntimeError(f"Hasta bulunamadi ({hasta_id}): once public demo verisi gerekir "
                               "(Supabase: supabase/seed.sql, SQLite: ortak_demo.demo_ekle)")
        _sil(hasta_id)
        kisileri_esitle()
        rng = random.Random(RNG_TOHUM)
        w = _W()
        _hasta_verisi(w, rng, hasta_id, simdi, days)
        _kohort(w, rng, research_patients, days, simdi.date())
        sayi = w.flush()
    db.execute("DELETE FROM guidance WHERE id IS NOT NULL")  # Supabase pg_safeupdate WHERE'siz DELETE'i reddeder
    sayi["guidance"] = toplu_ekle("guidance", GUIDANCE_KOLONLAR, guidance_satirlari())
    sayi["persons"] = int(db.one("SELECT COUNT(*) AS n FROM persons WHERE patient_id=?", (hasta_id,))["n"])
    return sayi


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Myosa AI demo verisi")
    ap.add_argument("--yalnizca-ai", action="store_true", help="yalnizca ai tablolarini doldur (public demo hastayi kurma)")
    ap.add_argument("--gun", type=int, default=21)
    ap.add_argument("--kohort", type=int, default=20)
    a = ap.parse_args(argv)
    if config.backend() == "supabase":
        print("Supabase backend: yalnızca ai tabloları doldurulur (public demo verisi supabase/seed.sql'den gelir).")
        sayi = seed_ai(HASTA_ID, a.gun, a.kohort)
    else:
        from myosa.data import ortak_demo
        if not a.yalnizca_ai:
            db.init_schema()
            ortak_demo.demo_ekle(HASTA_ID)
            print(f"SQLite: ortak tablolar ve demo hasta hazır ({config.db_path()}).")
        sayi = seed_ai(HASTA_ID, a.gun, a.kohort)
    print("ai tabloları dolduruldu:", {k: v for k, v in sayi.items() if v})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
