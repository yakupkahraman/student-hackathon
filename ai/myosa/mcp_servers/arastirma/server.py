"""arastirma: riza veren TUM hastalar uzerinde anonim kohort analizi (k-anonimlik, k>=5).

Bu sunucu hasta oturumuna bagli degildir; yalniz ai.cohort_patients + research_consent.consent=1 olanlari okur
(sentetik kohort; gercek hastalar public.hastalar'da durur ve bu sunucudan okunmaz).
Kimlik/ad donmez, kohort kimlikleri rastgele, yas 5'lik aralik, 5'ten kucuk gruplar gizlenir.
"""
import math
import random

from myosa.common import db, session
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer

srv = RefakatServer("arastirma")

K_MIN = 5
FEATURES = ["aksam_huzursuzluk_orani", "kaybolma_olayi", "hafiza_kaybi_orani", "uyku_dakika"]
NAMES = ["akşam ağırlıklı", "kaybolma eğilimli", "hafıza ağırlıklı"]   # ozellik 0,1,2'ye karsilik


def _band(age: int | None) -> str | None:
    if age is None:
        return None
    lo = (age // 5) * 5
    return f"{lo}-{lo + 4}"


def _patients() -> list[dict]:
    """Riza vermis kohort hastalarinin ozellikleri (ic kullanim; kimlik iceride tutulur, disari verilmez).

    Kaynak: ai.cohort_patients + ai.research_consent (consent=1). Tablo basina tek sorgu.
    """
    year = session.now().year
    pats = db.query("SELECT p.id AS id, p.birth_year AS birth_year FROM cohort_patients p "
                    "JOIN research_consent c ON c.patient_id = p.id WHERE c.consent=1 ORDER BY p.id")
    if not pats:
        return []
    ids = {p["id"] for p in pats}
    hepsi = "FROM {t} x JOIN cohort_patients p ON p.id = x.patient_id JOIN research_consent c ON c.patient_id = p.id WHERE c.consent=1"
    agit: dict[str, list[int]] = {}
    for r in db.query("SELECT x.patient_id AS pid, x.ts AS ts " + hepsi.format(t="observations") + " AND x.kind='agitation'"):
        agit.setdefault(r["pid"], []).append(int(r["ts"][11:13]))
    wand = {r["pid"]: int(r["n"]) for r in db.query(
        "SELECT x.patient_id AS pid, COUNT(*) AS n " + hepsi.format(t="observations") + " AND x.kind='wandering' GROUP BY x.patient_id")}
    rec = {r["pid"]: (int(r["n"]), int(r["f"] or 0)) for r in db.query(
        "SELECT x.patient_id AS pid, COUNT(*) AS n, SUM(CASE WHEN x.outcome IN ('forgot','confused') THEN 1 ELSE 0 END) AS f "
        + hepsi.format(t="recall_events") + " GROUP BY x.patient_id")}
    sl = {r["pid"]: float(r["m"]) for r in db.query(
        "SELECT x.patient_id AS pid, AVG(x.minutes) AS m " + hepsi.format(t="sleep_sessions")
        + " AND x.minutes IS NOT NULL GROUP BY x.patient_id")}
    out = []
    for p in pats:
        pid = p["id"]
        if pid not in ids:
            continue
        saatler = agit.get(pid, [])
        evening = sum(1 for h in saatler if 16 <= h < 21)
        n, f = rec.get(pid, (0, 0))
        out.append({
            "_id": pid, "yas": year - p["birth_year"] if p["birth_year"] else None,
            "f": [evening / len(saatler) if saatler else 0.0,
                  float(wand.get(pid, 0)),                         # kaybolma/dolasma gozlemi sayisi
                  f / n if n else 0.0,
                  sl.get(pid, 0.0)],
        })
    return out


def _band_counts(pats: list[dict]) -> dict:
    c: dict = {}
    for p in pats:
        b = _band(p["yas"])
        c[b] = c.get(b, 0) + 1
    return c


def _kmeans(X: list[list[float]], k: int, iters: int = 50) -> list[int]:
    """Deterministik k-means: ilk merkez ilk nokta, sonrakiler en uzak nokta (farthest-first)."""
    def d2(a, b):
        return sum((x - y) ** 2 for x, y in zip(a, b))
    cent = [X[0]]
    while len(cent) < k:
        cent.append(max(X, key=lambda x: min(d2(x, c) for c in cent)))
    assign = [-1] * len(X)
    for _ in range(iters):
        new = [min(range(k), key=lambda j: d2(x, cent[j])) for x in X]
        if new == assign:
            break
        assign = new
        for j in range(k):
            members = [X[i] for i in range(len(X)) if assign[i] == j]
            if members:
                cent[j] = [sum(col) / len(members) for col in zip(*members)]
    return assign


def _cluster(k: int) -> tuple[list[dict], list[int], list[str]]:
    pats = _patients()
    n, d = len(pats), len(FEATURES)
    mean = [sum(p["f"][j] for p in pats) / n for j in range(d)]
    std = [math.sqrt(sum((p["f"][j] - mean[j]) ** 2 for p in pats) / n) or 1.0 for j in range(d)]
    X = [[(p["f"][j] - mean[j]) / std[j] for j in range(d)] for p in pats]
    assign = _kmeans(X, k)
    # her kumeyi baskin ozelligine gore adlandir (acgozlu eslestirme)
    cent = {}
    for j in range(k):
        mem = [X[i] for i in range(n) if assign[i] == j]
        cent[j] = [sum(c) / len(mem) for c in zip(*mem)] if mem else [0.0] * d
    pairs = sorted(((cent[j][f], j, f) for j in cent for f in range(3)), reverse=True)
    names: dict[int, str] = {}
    used_f: set = set()
    for _, j, f in pairs:
        if j not in names and f not in used_f:
            names[j] = NAMES[f]
            used_f.add(f)
    extra = 0
    for j in range(k):
        if j not in names:
            extra += 1
            names[j] = f"karma grup {extra}"
    return pats, assign, [names[j] for j in range(k)]


def _means(members: list[dict]) -> dict:
    return {FEATURES[j]: round(sum(p["f"][j] for p in members) / len(members), 3) for j in range(len(FEATURES))}


@srv.tool()
def export_anonymized_cohort() -> dict:
    """Araştırma izni veren hastaların anonim tablosu: rastgele kohort kimliği, 5'lik yaş aralığı, özellikler. 5'ten az üyeli yaş grubu gizlenir."""
    pats = _patients()
    if len(pats) < K_MIN:
        return err("insufficient_data", f"Anonimlik için en az {K_MIN} hasta gerekir")
    counts = _band_counts(pats)
    ids = random.sample(range(1, 1000), len(pats))
    rows, hidden = [], 0
    for cid, p in zip(ids, pats):
        b = _band(p["yas"])
        small = counts[b] < K_MIN
        hidden += small
        rows.append({"kohort_id": f"K-{cid:03d}", "yas_araligi": "gizli" if small else b,
                     **{FEATURES[j]: round(p["f"][j], 3) for j in range(len(FEATURES))}})
    random.shuffle(rows)
    return ok(hasta_sayisi=len(rows), k_anonimlik=K_MIN, yas_gizlenen_kayit=hidden, kayitlar=rows)


@srv.tool()
def cluster_patients(k: int = 3) -> dict:
    """Riza veren hastaları k-means ile gruplar (akşam ağırlıklı, kaybolma eğilimli, hafıza ağırlıklı). 5'ten küçük gruplar gizlenir."""
    if not 2 <= k <= 6:
        return err("invalid", "k 2 ile 6 arasında olmalı")
    if len(_patients()) < K_MIN * 2:
        return err("insufficient_data", "Kümeleme için yeterli hasta yok")
    pats, assign, names = _cluster(k)
    gruplar, hidden = [], 0
    for j in range(k):
        mem = [pats[i] for i in range(len(pats)) if assign[i] == j]
        if len(mem) < K_MIN:
            hidden += 1
            continue
        gruplar.append({"grup": names[j], "uye_sayisi": len(mem), "ortalamalar": _means(mem)})
    return ok(k=k, gruplar=gruplar, gizlenen_grup_sayisi=hidden, k_anonimlik=K_MIN)


@srv.tool()
def get_cohort_insights(k: int = 3) -> dict:
    """Her grubun boyutu, özellik ortalamaları ve o grupta en iyi işe yarayan yöntemler."""
    if not 2 <= k <= 6:
        return err("invalid", "k 2 ile 6 arasında olmalı")
    if len(_patients()) < K_MIN * 2:
        return err("insufficient_data", "Yeterli hasta yok")
    pats, assign, names = _cluster(k)
    strat: dict[str, list[dict]] = {}
    for r in db.query("SELECT s.patient_id AS pid, s.name AS name, s.tried AS tried, s.succeeded AS succeeded "
                      "FROM strategies s JOIN research_consent c ON c.patient_id = s.patient_id WHERE c.consent=1"):
        strat.setdefault(r["pid"], []).append(r)
    gruplar, hidden = [], 0
    for j in range(k):
        mem = [pats[i] for i in range(len(pats)) if assign[i] == j]
        if len(mem) < K_MIN:
            hidden += 1
            continue
        agg: dict[str, list[int]] = {}
        for p in mem:
            for s in strat.get(p["_id"], []):
                a = agg.setdefault(s["name"], [0, 0])
                a[0] += s["tried"] or 0
                a[1] += s["succeeded"] or 0
        rank = sorted(((n, (s + 1) / (t + 2), t) for n, (t, s) in agg.items() if t >= K_MIN), key=lambda x: (-x[1], x[0]))
        gruplar.append({"grup": names[j], "uye_sayisi": len(mem), "ortalamalar": _means(mem),
                        "en_basarili_yontemler": [{"yontem": n, "basari_orani": round(r, 3), "denenen": t} for n, r, t in rank[:3]]})
    return ok(gruplar=gruplar, gizlenen_grup_sayisi=hidden, k_anonimlik=K_MIN)


if __name__ == "__main__":
    srv.run()
