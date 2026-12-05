import math


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _hm(v) -> str | None:
    return v[:5] if isinstance(v, str) and len(v) >= 5 else None


def bolge_aktif(bolge: dict, hm: str) -> bool:
    """Bolgenin izinli saat araligi yoksa her zaman, varsa 'HH:MM' o aralikta mi (gece asan aralik desteklenir)."""
    bas, bit = _hm(bolge.get("izinli_bas")), _hm(bolge.get("izinli_bit"))
    if not bas or not bit:
        return True
    return bas <= hm < bit if bas <= bit else (hm >= bas or hm < bit)


def bolge_icinde(bolgeler: list[dict], enlem: float, boylam: float, hm: str | None = None) -> dict | None:
    """Noktanin icinde bulundugu (saati gecerli) ilk guvenli bolge; yoksa None."""
    for b in bolgeler:
        if hm is not None and not bolge_aktif(b, hm):
            continue
        if haversine_m(enlem, boylam, b["enlem"], b["boylam"]) <= b["yaricap_m"]:
            return b
    return None


def en_yakin_bolge(bolgeler: list[dict], enlem: float, boylam: float, hm: str | None = None) -> tuple[dict | None, float]:
    """(bolge, kenara_uzaklik_m): kenara en yakin bolge; kenar icindeyse uzaklik <= 0."""
    best, best_d = None, float("inf")
    for b in bolgeler:
        if hm is not None and not bolge_aktif(b, hm):
            continue
        d = haversine_m(enlem, boylam, b["enlem"], b["boylam"]) - b["yaricap_m"]
        if d < best_d:
            best, best_d = b, d
    return best, (best_d if best is not None else 0.0)


def ev_ile(bolgeler: list[dict], ev: dict) -> list[dict]:
    """Guvenli bolgeler; 'Ev' adli bolge yoksa ``kaynak.ev()`` sonucundan turetilip basa eklenir."""
    bl = list(bolgeler)
    if ev.get("enlem") is not None and not any((b["ad"] or "").strip().lower() == "ev" for b in bl):
        bl.insert(0, {"id": None, "ad": "Ev", "enlem": ev["enlem"], "boylam": ev["boylam"],
                      "yaricap_m": ev["yaricap_m"], "izinli_bas": None, "izinli_bit": None})
    return bl
