"""hafiza: profildeki (hastalar.profil) kisileri ai.persons tablosuna esitler.

Profil ortak veridir (yalnizca ``kaynak`` uzerinden okunur); ``persons`` tablosu anilar ve onay kuyrugu
icin kisi kimligi (id) saglar. Profil kisileri ``source='profil'`` ile tutulur.
"""
import re
import unicodedata

from myosa.common import db, kaynak, session


def norm(text: str) -> str:
    text = (text or "").replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", text).strip()


VARSAYILAN_VEFAT_NOTU = "Bu kişi vefat etti. Konuyu nazikçe, duyguya eşlik ederek ele alın; yalan söylemeyin."


def _profil_kisileri() -> list[dict]:
    out = []
    for a in kaynak.aile():
        if a.get("ad"):
            out.append({"ad": a["ad"].strip(), "yakinlik": a.get("yakinlik"), "vefat": 0,
                        "note": None, "description": a.get("not")})
    for v in kaynak.vefat_edenler():
        if v.get("ad"):
            out.append({"ad": v["ad"].strip(), "yakinlik": v.get("yakinlik"), "vefat": 1,
                        "note": v.get("sorulursa") or VARSAYILAN_VEFAT_NOTU, "description": None})
    return out


def kisileri_esitle() -> dict:
    """Profildeki aile ve vefat edenleri persons'a ``source='profil'`` olarak upsert eder (ad + hasta).

    Profilde artik olmayan ``source='profil'`` kisiler silinmez, ``status='pasif'`` yapilir (anilari kalsin).
    Doner {"eklenen", "guncellenen", "pasiflenen", "degisti"}.
    """
    pid = session.current().patient_id
    mevcut = db.query("SELECT * FROM persons WHERE patient_id=?", (pid,))
    anahtar: dict[str, dict] = {}
    for p in mevcut:                       # ayni adli birden cok kayitta profil olan onceliklidir
        k = norm(p["name"])
        if k not in anahtar or (p.get("source") == "profil" and anahtar[k].get("source") != "profil"):
            anahtar[k] = p
    eklenen = guncellenen = pasiflenen = 0
    gorulen: set[str] = set()
    for k in _profil_kisileri():
        nk = norm(k["ad"])
        gorulen.add(nk)
        p = anahtar.get(nk)
        if p is None:
            db.insert("persons", {"patient_id": pid, "name": k["ad"], "relation": k["yakinlik"],
                                  "description": k["description"], "status": "approved", "source": "profil",
                                  "deceased": k["vefat"], "note": k["note"], "created_at": session.now_iso()})
            eklenen += 1
            continue
        istenen = {"relation": k["yakinlik"], "description": k["description"], "status": "approved",
                   "source": "profil", "deceased": k["vefat"], "note": k["note"]}
        if all(p.get(c) == v or (c == "deceased" and int(p.get(c) or 0) == v) for c, v in istenen.items()):
            continue
        db.execute("UPDATE persons SET relation=?, description=?, status=?, source=?, deceased=?, note=? "
                   "WHERE id=?", (*istenen.values(), p["id"]))
        guncellenen += 1
    for p in mevcut:
        if p.get("source") == "profil" and norm(p["name"]) not in gorulen and p.get("status") != "pasif":
            db.execute("UPDATE persons SET status='pasif' WHERE id=?", (p["id"],))
            pasiflenen += 1
    return {"eklenen": eklenen, "guncellenen": guncellenen, "pasiflenen": pasiflenen,
            "degisti": bool(eklenen or guncellenen or pasiflenen)}
