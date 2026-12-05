"""Demo veritabani: Ayse Teyze (p-ayse) 21 gunluk gecmis + 20 anonim arastirma hastasi.

    python -m myosa.data.seed          # varsayilan DB'yi bastan olusturur
    seed(db_path=None, days=21, research_patients=20)
"""
import json
import random
from datetime import date, datetime, timedelta

from myosa.common import config, db, embedding
from myosa.data.guidance import GUIDANCE

PID = "p-ayse"
TODAY = date(2026, 12, 5)
NOW = datetime(2026, 12, 5, 16, 45)
HOME = (41.0505, 28.9938)
TABLES = ["patients", "persons", "places", "memories", "recall_events", "medications", "medication_logs",
          "routines", "observations", "vitals", "sleep_sessions", "locations", "notifications", "reminders",
          "strategies", "strategy_outcomes", "guidance", "reports", "messages", "research_consent", "audit_log"]


class _W:
    """Toplu yazim yardimcisi."""
    def __init__(self, conn):
        self.conn, self.buf = conn, {}

    def add(self, table: str, row: dict):
        row = dict(row)
        if table != "research_consent":
            row.setdefault("id", db.new_id())
        self.buf.setdefault(table, []).append(row)

    def flush(self):
        for table, rows in self.buf.items():
            cols = list(dict.fromkeys(c for r in rows for c in r))
            self.conn.executemany(
                f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                [[json.dumps(r.get(c), ensure_ascii=False) if isinstance(r.get(c), (dict, list)) else r.get(c) for c in cols] for r in rows])
        self.conn.commit()
        self.buf = {}


def _iso(d: date, minute_of_day: int) -> str:
    return datetime(d.year, d.month, d.day, minute_of_day // 60, minute_of_day % 60).isoformat(timespec="seconds")


def _emb(text: str) -> list[float]:
    return [round(x, 4) for x in embedding.embed(text)]


def _agitation_minutes(rng: random.Random, today: bool) -> list[int]:
    n = rng.randint(3, 5) if today else rng.randint(2, 4)
    mins = [rng.randint(17 * 60, 21 * 60) for _ in range(n)]
    if rng.random() < 0.2:
        mins.append(rng.randint(14 * 60, 16 * 60 + 30))
    if today:
        mins = [m for m in mins if m <= 16 * 60 + 45] + [16 * 60 + 20, 16 * 60 + 38]   # bugun erken basladi
    return sorted(mins)


TOPICS = ["Elif'in ziyareti", "ilaç saati", "öğle yemeği", "Mehmet'in telefonu", "komşu Hatice", "bugün günlerden ne",
          "Zeynep'in işi", "çay saati", "kapıdaki zil"]


def _seed_ayse(w: _W, rng: random.Random, days: int):
    w.add("patients", {"id": PID, "pseudonym": "A.T.", "display_name": "Ayşe Teyze", "birth_year": 1948,
                       "profile": {"meslek": "emekli terzi", "sevdikleri": ["eski şarkılar", "dikiş", "çay", "fotoğraf albümü"]},
                       "home_lat": HOME[0], "home_lon": HOME[1], "home_address": "Yıldız Mah. Çınar Sok. No:5, Beşiktaş",
                       "safe_radius_m": 300, "created_at": "2026-11-10T10:00:00"})
    w.add("research_consent", {"patient_id": PID, "consent": 1, "consented_at": "2026-11-12T10:00:00"})
    persons = [("per-elif", "Elif", "torun", "Ayşe Teyze'nin torunu, üniversite öğrencisi. Hafta sonları gelir.",
                ["Elif geçen pazar kek yaptı ve birlikte yediler.", "Elif üniversitede okuyor, her hafta sonu ziyarete geliyor."]),
               ("per-mehmet", "Mehmet", "oğlu", "Oğlu. Her akşam telefonla arar.",
                ["Mehmet her akşam 17.30 civarı telefonla arar.", "Mehmet bahçeye çiçek dikmeyi sever."]),
               ("per-zeynep", "Zeynep", "kızı", "Kızı. Hastanede hemşire, yakında oturur.",
                ["Zeynep hastanede hemşire olarak çalışıyor."]),
               ("per-hatice", "Hatice", "komşu", "Alt kat komşusu. Birlikte çay içerler.",
                ["Hatice komşu öğleden sonra bazen çay içmeye gelir."]),
               ("per-kaya", "Dr. Kaya", "doktor", "Düzenli kontrol yapan doktor.",
                ["Dr. Kaya ayda bir kontrole çağırır."])]
    for pid_, name, rel, desc, mems in persons:
        w.add("persons", {"id": pid_, "patient_id": PID, "name": name, "relation": rel, "description": desc,
                          "status": "approved", "created_at": "2026-11-10T10:00:00"})
        for m in mems:
            w.add("memories", {"patient_id": PID, "kind": "event", "content": m, "person_id": pid_, "status": "approved",
                               "source": "family", "embedding": _emb(m), "created_at": "2026-11-11T10:00:00",
                               "reviewed_at": "2026-11-11T12:00:00", "reviewed_by": "family"})
    for name, desc in [("Ev", "Yıldız Mah. Çınar Sok. No:5"), ("Çınar Sokak parkı", "Evin yakınında, sabah yürüyüş yeri"),
                       ("Mahalle pazarı", "Cuma günleri kurulur")]:
        w.add("places", {"patient_id": PID, "name": name, "description": desc, "created_at": "2026-11-10T10:00:00"})

    meds = {"Kan basıncı ilacı": ("1 tablet", "09:00"), "Hafıza ilacı": ("1 tablet", "21:00")}
    med_ids = {}
    for name, (dose, t) in meds.items():
        med_ids[name] = db.new_id()
        w.add("medications", {"id": med_ids[name], "patient_id": PID, "name": name, "dose": dose, "times": [t],
                              "window_minutes": 120, "active": 1})
    for title, t, dur, flex, kind in [("Kahvaltı", "08:30", 30, 0, "meal"), ("Yürüyüş", "11:00", 30, 1, "walk"),
                                      ("Öğle yemeği", "12:30", 45, 0, "meal"), ("Su içme", "15:00", 5, 1, "water"),
                                      ("Telefonla arama", "17:30", 20, 1, "call"), ("Akşam yemeği", "19:00", 45, 0, "meal"),
                                      ("Uyku", "22:30", 480, 0, "sleep")]:
        w.add("routines", {"patient_id": PID, "title": title, "time": t, "duration_minutes": dur, "flexible": flex, "kind": kind})

    dates = [TODAY - timedelta(days=i) for i in range(days, -1, -1)]   # son gun = bugun
    wander_day = TODAY - timedelta(days=3)
    for d in dates:
        is_today = d == TODAY
        limit = 16 * 60 + 45 if is_today else 24 * 60
        agit = _agitation_minutes(rng, is_today)
        for m in agit:
            w.add("observations", {"patient_id": PID, "ts": _iso(d, m), "kind": "agitation", "severity": rng.choice([1, 2, 2, 3]),
                                   "note": "huzursuz, dolaşıyor", "source": rng.choice(["family", "sensor"])})
        # tekrar eden sorular
        reps = [rng.choice([rng.randint(10 * 60, 16 * 60), rng.randint(17 * 60, 21 * 60)]) for _ in range(rng.randint(2, 4))]
        if is_today:
            reps += [rng.randint(14 * 60, 16 * 60 + 40) for _ in range(5)]
        for m in sorted(reps):
            if m > limit:
                continue
            w.add("observations", {"patient_id": PID, "ts": _iso(d, m), "kind": "repeat_question", "severity": 1,
                                   "note": "aynı soruyu tekrar sordu", "source": "agent"})
            w.add("recall_events", {"patient_id": PID, "ts": _iso(d, m), "topic": rng.choice(TOPICS),
                                    "outcome": "repeated_question", "detail": "aynı soru tekrar edildi"})
        w.add("observations", {"patient_id": PID, "ts": _iso(d, 10 * 60), "kind": "mood", "severity": rng.choice([0, 1]),
                               "note": "sabah keyifli", "source": "family"})
        for _ in range(5 if not is_today else 6):
            m = rng.randint(9 * 60, min(limit, 21 * 60) - 1) if not is_today else rng.randint(9 * 60, 16 * 60 + 40)
            fp = 0.4 if is_today else 0.25
            w.add("recall_events", {"patient_id": PID, "ts": _iso(d, m), "topic": rng.choice(TOPICS),
                                    "outcome": "forgot" if rng.random() < fp else "remembered"})
        w.add("sleep_sessions", {"patient_id": PID, "date": d.isoformat(),
                                 "minutes": rng.randint(325, 355) if is_today else rng.randint(380, 440),
                                 "awakenings": rng.randint(3, 4) if is_today else rng.randint(1, 3)})
        if d == wander_day:
            w.add("observations", {"patient_id": PID, "ts": _iso(d, 18 * 60 + 20), "kind": "wandering", "severity": 3,
                                   "note": "kapıdan çıkıp sokağa yürüdü", "source": "sensor"})
        # ilaclar
        for name, (dose, t) in meds.items():
            sched = int(t[:2]) * 60 + int(t[3:])
            if sched + 20 > limit and is_today:
                continue
            if not is_today and rng.random() < 0.06:
                continue                                         # ara sira atlanir
            taken = sched + (12 if is_today else rng.randint(-5, 45))
            w.add("medication_logs", {"patient_id": PID, "medication_id": med_ids[name], "scheduled_time": t,
                                      "date": d.isoformat(), "taken_at": _iso(d, taken), "source": "patient"})
        # nabiz/adim: 10 dk arayla 07:00-23:00
        for m in range(7 * 60, 23 * 60 + 1, 10):
            if m > limit:
                break
            hr = 70 + 4 * (1 if 9 * 60 <= m <= 18 * 60 else 0) + rng.randint(-3, 3)
            if any(-20 <= m - a <= 25 for a in agit):
                hr += rng.randint(10, 16)
            if is_today and m > 16 * 60 + 15:
                hr += int((m - (16 * 60 + 15)) * 0.45)           # bugun 16:15'ten sonra yukselis
            steps = rng.randint(0, 70) if 8 * 60 <= m <= 20 * 60 else rng.randint(0, 8)
            w.add("vitals", {"patient_id": PID, "ts": _iso(d, m), "heart_rate": hr, "steps": steps})
        # konum: evde
        for m in range(8 * 60, 20 * 60 + 1, 30):
            if m > limit:
                break
            if d == wander_day and 18 * 60 + 15 <= m <= 19 * 60:
                continue
            w.add("locations", {"patient_id": PID, "ts": _iso(d, m), "lat": HOME[0] + rng.uniform(-0.0002, 0.0002),
                                "lon": HOME[1] + rng.uniform(-0.0002, 0.0002), "label": "evde"})
        if d == wander_day:   # guvenli bolgeden cikis (~550 m kuzey-dogu) ve donus
            for m, f in [(18 * 60 + 15, 0.0), (18 * 60 + 25, 0.0025), (18 * 60 + 35, 0.005), (18 * 60 + 45, 0.0025), (18 * 60 + 55, 0.0)]:
                w.add("locations", {"patient_id": PID, "ts": _iso(d, m), "lat": HOME[0] + f, "lon": HOME[1] + f * 0.7,
                                    "label": "dışarıda" if f > 0.002 else "evde"})
    # yontemler
    for name, desc, tried, succ in [
            ("Eski şarkılar", "Gençliğinde sevdiği şarkıları açmak", 14, 12),
            ("Çay ikramı", "Sakin bir çay molası vermek", 10, 5),
            ("Fotoğraf albümü", "Aile fotoğraflarına birlikte bakmak", 8, 4),
            ("Tartışmak/düzeltmek", "Yanlış söylediğini düzeltmeye çalışmak", 6, 1),
            ("Sakin ışık ve ortam", "Akşam ışıkları yakıp gürültüyü azaltmak", 2, 1),
            ("Dikiş kutusuyla meşgul etme", "Düğme ve kumaş sıralama gibi basit işler", 0, 0)]:
        sid = db.new_id()
        w.add("strategies", {"id": sid, "patient_id": PID, "name": name, "description": desc, "tried": tried, "succeeded": succ})
        for i in range(tried):
            d = TODAY - timedelta(days=rng.randint(1, days))
            w.add("strategy_outcomes", {"patient_id": PID, "strategy_id": sid, "ts": _iso(d, rng.randint(17 * 60, 20 * 60)),
                                        "worked": 1 if i < succ else 0})


# --- arastirma hastalari ---------------------------------------------------------------------

PHENOTYPES = ["aksam"] * 6 + ["kaybolma"] * 7 + ["hafiza"] * 7
BIRTHS = ([1953, 1954, 1955, 1952, 1951] + [1947, 1946, 1949, 1945, 1948] + [1942, 1943, 1941, 1944, 1940, 1942]
          + [1937, 1938, 1936, 1939])   # 20 kisi: 70-74 (5), 75-79 (5), 80-84 (6), 85-89 (4, k<5 -> gizlenir)

STRATS = {"aksam": [("Eski şarkılar", .85), ("Çay ikramı", .6), ("Sakin ışık ve ortam", .7), ("Tartışmak/düzeltmek", .15)],
          "kaybolma": [("Birlikte yürüyüş", .8), ("Eski şarkılar", .5), ("Kapıya uyarı işareti", .65), ("Tartışmak/düzeltmek", .15)],
          "hafiza": [("Fotoğraf albümü", .8), ("Not ve hatırlatıcı kartları", .7), ("Eski şarkılar", .55), ("Tartışmak/düzeltmek", .1)]}


def _seed_research(w: _W, rng: random.Random, n: int, days: int):
    for i in range(n):
        ph = PHENOTYPES[i % len(PHENOTYPES)]
        pid = f"r-{i + 1:03d}"
        w.add("patients", {"id": pid, "pseudonym": f"R{i + 1:03d}", "display_name": f"Anonim {i + 1}",
                           "birth_year": BIRTHS[i % len(BIRTHS)], "home_lat": 41.0 + rng.random() * .1,
                           "home_lon": 28.9 + rng.random() * .1, "safe_radius_m": 300, "created_at": "2026-11-10T10:00:00"})
        w.add("research_consent", {"patient_id": pid, "consent": 1, "consented_at": "2026-11-12T10:00:00"})
        for d in (TODAY - timedelta(days=k) for k in range(1, days + 1)):
            if ph == "aksam":
                for _ in range(rng.randint(2, 4)):
                    m = rng.randint(17 * 60, 21 * 60) if rng.random() < .92 else rng.randint(9 * 60, 15 * 60)
                    w.add("observations", {"patient_id": pid, "ts": _iso(d, m), "kind": "agitation", "severity": rng.randint(1, 3), "source": "family"})
            elif rng.random() < (.35 if ph == "kaybolma" else .3):
                w.add("observations", {"patient_id": pid, "ts": _iso(d, rng.randint(8 * 60, 22 * 60)), "kind": "agitation", "severity": rng.randint(1, 2), "source": "family"})
            if ph == "kaybolma" and rng.random() < .22:
                w.add("observations", {"patient_id": pid, "ts": _iso(d, rng.randint(10 * 60, 19 * 60)), "kind": "wandering", "severity": 3, "source": "sensor"})
            fp = .65 if ph == "hafiza" else .15
            for _ in range(4):
                w.add("recall_events", {"patient_id": pid, "ts": _iso(d, rng.randint(9 * 60, 20 * 60)), "topic": rng.choice(TOPICS),
                                        "outcome": "forgot" if rng.random() < fp else "remembered"})
            mean = {"aksam": 400, "kaybolma": 320, "hafiza": 400}[ph]
            w.add("sleep_sessions", {"patient_id": pid, "date": d.isoformat(), "minutes": mean + rng.randint(-30, 30),
                                     "awakenings": rng.randint(1, 4)})
        for name, p in STRATS[ph]:
            tried = rng.randint(6, 12)
            succ = sum(rng.random() < p for _ in range(tried))
            w.add("strategies", {"patient_id": pid, "name": name, "tried": tried, "succeeded": succ})


def seed(db_path: str | None = None, days: int = 21, research_patients: int = 20) -> dict:
    """Demo verisini yazar (tablolar once bosaltilir). Ozet sayilari dondurur."""
    path = db_path or config.db_path()
    conn = db.connect(path)
    db.init_schema(conn)
    for t in TABLES:
        conn.execute(f"DELETE FROM {t}")
    conn.commit()
    rng = random.Random(20261205)
    w = _W(conn)
    _seed_ayse(w, rng, days)
    _seed_research(w, rng, research_patients, days)
    for g in GUIDANCE:
        w.add("guidance", {**g, "embedding": _emb(g["title"] + " " + g["content"] + " " + g["tags"])})
    w.flush()
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    conn.close()
    db.reset_connection()
    return counts


if __name__ == "__main__":
    c = seed()
    print(f"Demo veritabanı hazır: {config.db_path()}")
    print({k: v for k, v in c.items() if v})
