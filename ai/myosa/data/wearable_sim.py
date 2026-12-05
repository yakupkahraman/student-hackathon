"""Canli demo icin giyilebilir (nabiz/adim) verisi uretir (ai.vitals tablosuna yazar).

    simulate(HASTA_ID, "2026-12-05T16:45:00", 30, pattern="rising")
    python -m myosa.data.wearable_sim --start 2026-12-05T16:45 --minutes 30 --pattern spike
"""
import argparse
import random
from datetime import datetime, timedelta

from myosa.common import db, session
from myosa.data.toplu import toplu_ekle

VARSAYILAN_HASTA = "00000000-0000-4000-b000-000000000001"


def simulate(patient_id: str, start, minutes: int, pattern: str = "normal", db_path: str | None = None) -> list[dict]:
    """start'tan itibaren dakikada bir olcum ekler. pattern: rising | normal | spike.

    ``db_path`` eski imza uyumu icindir, kullanilmaz (arka uc ``config.backend()`` ile secilir).
    """
    if pattern not in ("rising", "normal", "spike"):
        raise ValueError("pattern: rising | normal | spike")
    t0 = datetime.fromisoformat(start) if isinstance(start, str) else start
    rng = random.Random(f"{patient_id}{t0.isoformat()}{pattern}")
    rows = []
    for i in range(max(0, minutes)):
        if pattern == "rising":
            hr = 74 + 28 * i / max(1, minutes - 1) + rng.uniform(-2, 2)
        elif pattern == "spike":
            mid = minutes // 2
            hr = 74 + (38 if mid <= i < mid + max(3, minutes // 5) else 0) + rng.uniform(-2, 2)
        else:
            hr = 73 + rng.uniform(-4, 4)
        rows.append({"id": db.new_id(), "patient_id": patient_id, "ts": (t0 + timedelta(minutes=i)).isoformat(timespec="seconds"),
                     "heart_rate": int(round(hr)), "steps": rng.randint(0, 25)})
    toplu_ekle("vitals", ["id", "patient_id", "ts", "heart_rate", "steps"],
               [[r["id"], r["patient_id"], r["ts"], r["heart_rate"], r["steps"]] for r in rows])
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Giyilebilir veri simülasyonu")
    ap.add_argument("--patient", default=VARSAYILAN_HASTA)
    ap.add_argument("--start", default=None, help="ISO zaman; varsayılan: şimdi (REFAKAT_NOW)")
    ap.add_argument("--minutes", type=int, default=30)
    ap.add_argument("--pattern", default="rising", choices=["rising", "normal", "spike"])
    a = ap.parse_args()
    out = simulate(a.patient, a.start or session.now().isoformat(), a.minutes, a.pattern)
    print(f"{len(out)} ölçüm eklendi ({a.pattern}); son nabız: {out[-1]['heart_rate'] if out else '-'}")
