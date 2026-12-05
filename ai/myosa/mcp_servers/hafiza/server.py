"""hafiza: kisiler, anilar, onay kuyrugu, hatirlama/unutma kayitlari.

Celiski sezgisi (deterministik, basit): yeni anı ile ayni kisiye bagli (veya ikisi de kisisiz)
onayli bir anı arasinda embedding benzerligi >= CONFLICT_SIM ise ve metinler
  (a) olumsuzluk bakimindan farkliysa (degil/yok/hayir/-me/-ma ekli fiil), veya
  (b) rakam kumeleri farkliysa, veya
  (c) gun/ay adi kumeleri farkliysa
celiski sayilir: yeni kayit 'conflict' olur, conflict_with = onayli kaydin id'si.
Onayli kayit hicbir zaman degistirilmez (sadece review_memory ile).
"""
import json
import re
from datetime import date as date_, timedelta

from myosa.common import db, session
from myosa.common.embedding import cosine, embed
from myosa.common.errors import err, ok
from myosa.common.server_base import RefakatServer
from myosa.mcp_servers.hafiza.kisiler import kisileri_esitle, norm as _norm  # noqa: F401  (kisileri_esitle yeniden disa verilir)

srv = RefakatServer("hafiza")

CONFLICT_SIM = 0.45
OUTCOMES = {"remembered", "forgot", "repeated_question", "confused"}
KINDS = {"event", "fact", "preference"}
_NEG = {"degil", "yok", "hayir", "asla", "hic", "hicbir", "degildi", "olmadi"}
_TIME_WORDS = {"pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar",
               "ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos",
               "eylul", "ekim", "kasim", "aralik", "sabah", "ogle", "aksam", "gece"}


def _toks(text: str) -> list[str]:
    return _norm(text).split()


def _has_neg(text: str) -> bool:
    for t in _toks(text):
        if t in _NEG or (len(t) > 4 and re.search(r"(mez|maz|medi|madi|memis|mamis|meyecek|mayacak)$", t)):
            return True
    return False


def _conflicts(a: str, b: str) -> bool:
    if _has_neg(a) != _has_neg(b):
        return True
    na, nb = set(re.findall(r"\d+", _norm(a))), set(re.findall(r"\d+", _norm(b)))
    if na != nb and (na or nb):
        return True
    ta, tb = set(_toks(a)) & _TIME_WORDS, set(_toks(b)) & _TIME_WORDS
    return ta != tb and bool(ta or tb)


def _pid() -> str:
    return session.current().patient_id


def _person_brief(p: dict) -> dict:
    out = {"id": p["id"], "ad": p["name"], "iliski": p.get("relation"), "aciklama": p.get("description"),
           "durum": p.get("status"), "vefat": bool(int(p.get("deceased") or 0))}
    if out["vefat"]:
        out["sorulursa"] = p.get("note")
    return out


def _vefat_ozeti(p: dict) -> str:
    """Vefat eden kisi icin hasta ajaninin kullanacagi metin (kisi 'yasiyor' gibi anlatilmaz)."""
    return f"{p['name']} ({p.get('relation') or 'yakın'}) vefat etti. Sorulursa: {p.get('note') or ''}".strip()


def _kisiler() -> list[dict]:
    """Profille esitler, sonra bu hastanin kisilerini doner (degisiklik yoksa tek sorgu)."""
    kisileri_esitle()
    return db.query("SELECT * FROM persons WHERE patient_id=?", (_pid(),))


def _mem_brief(m: dict) -> dict:
    return {"id": m["id"], "icerik": m["content"], "tur": m["kind"], "tarih": m.get("occurred_at"),
            "durum": m["status"], "kisi_id": m.get("person_id")}


def _match(person: dict, q: str) -> bool:
    name, rel = _norm(person["name"]), _norm(person.get("relation") or "")
    qt = _toks(q)
    if not qt:
        return False
    qn = " ".join(qt)
    if qn in (name, rel):
        return True
    cand = set(name.split()) | set(rel.split())
    for t in qt:
        for c in cand:
            if c and len(c) >= 3 and (t == c or t.startswith(c) or (len(t) >= 3 and c.startswith(t))):
                return True
    return False


@srv.tool()
def find_person(name: str) -> dict:
    """Ada veya ilişkiye göre kişi bul (ör. 'Elif', 'torunum'). Birden çok eşleşme varsa adayları döner."""
    rows = [p for p in _kisiler() if p.get("status") == "approved"]
    hits = [p for p in rows if _match(p, name)]
    if not hits:
        return err("not_found", f"'{name}' adında veya ilişkisinde kişi bulunamadı")
    if len(hits) > 1:
        return err("ambiguous", f"'{name}' için {len(hits)} kişi eşleşti, hangisi?",
                   candidates=[_person_brief(p) for p in hits])
    p = hits[0]
    if int(p.get("deceased") or 0):
        return ok(kisi=_person_brief(p), vefat=True, sorulursa=p.get("note"), ozet=_vefat_ozeti(p))
    return ok(kisi=_person_brief(p), vefat=False, ozet=f"{p['name']} ({p.get('relation') or 'kişi'})")


@srv.tool()
def get_person_context(person_id: str) -> dict:
    """Kişinin bilgisi ve onaylı son 5 anısı."""
    kisileri_esitle()
    p = db.one("SELECT * FROM persons WHERE id=? AND patient_id=?", (person_id, _pid()))
    if not p:
        return err("not_found", "kişi bulunamadı")
    mems = db.query(
        "SELECT * FROM memories WHERE patient_id=? AND person_id=? AND status='approved' "
        "ORDER BY COALESCE(occurred_at, created_at) DESC LIMIT 5", (_pid(), person_id))
    vefat = bool(int(p.get("deceased") or 0))
    ozet = (_vefat_ozeti(p) + f" {len(mems)} onaylı anı." if vefat
            else f"{p['name']}: {p.get('relation') or ''}. {len(mems)} onaylı anı.")
    return ok(kisi=_person_brief(p), vefat=vefat, anilar=[_mem_brief(m) for m in mems], ozet=ozet)


@srv.tool()
def search_memories(query: str, limit: int = 5) -> dict:
    """Onaylı anılarda anlamsal arama yapar."""
    qv = embed(query)
    scored = []
    for m in db.query("SELECT * FROM memories WHERE patient_id=? AND status='approved'", (_pid(),)):
        if not m.get("embedding"):
            continue
        s = cosine(qv, json.loads(m["embedding"]))
        if s > 0.05:
            scored.append((s, m))
    scored.sort(key=lambda x: -x[0])
    res = [{**_mem_brief(m), "skor": round(s, 3)} for s, m in scored[:max(1, limit)]]
    return ok(sonuclar=res, sayi=len(res), ozet=(res[0]["icerik"] if res else "İlgili onaylı anı yok."))


def _resolve_person(name: str | None) -> str | None:
    if not name:
        return None
    n = _norm(name)
    for p in db.query("SELECT * FROM persons WHERE patient_id=?", (_pid(),)):
        if _norm(p["name"]) == n:
            return p["id"]
    return db.insert("persons", {"patient_id": _pid(), "name": name.strip(), "status": "pending",
                                 "created_at": session.now_iso()})


@srv.tool(write=True)
def propose_memory(content: str, kind: str = "event", person_name: str | None = None,
                   place_name: str | None = None, occurred_at: str | None = None) -> dict:
    """Hastanın anlattığı bilgiyi onay bekleyen anı olarak kaydeder; onaylı kayıtla çelişirse 'conflict' işaretler."""
    content = (content or "").strip()
    if not content:
        return err("invalid", "içerik boş")
    if kind not in KINDS:
        return err("invalid", f"tür şunlardan biri olmalı: {sorted(KINDS)}")
    person_id = _resolve_person(person_name)
    vec = embed(content)
    status, conflict_with = "pending", None
    approved = db.query("SELECT * FROM memories WHERE patient_id=? AND status='approved'", (_pid(),))
    best = 0.0
    for m in approved:
        if m.get("person_id") != person_id or not m.get("embedding"):
            continue
        sim = cosine(vec, json.loads(m["embedding"]))
        if sim >= CONFLICT_SIM and sim > best and _conflicts(content, m["content"]):
            best, conflict_with, status = sim, m["id"], "conflict"
    s = session.current()
    mid = db.insert("memories", {
        "patient_id": s.patient_id, "kind": kind, "content": content, "person_id": person_id,
        "place_name": (place_name or "").strip() or None, "occurred_at": occurred_at, "status": status, "source": "patient",
        "conflict_with": conflict_with, "created_by_agent": s.agent_role,
        "conversation_id": s.conversation_id, "embedding": json.dumps(vec), "created_at": session.now_iso()})
    ozet = ("Mevcut onaylı bilgiyle çelişiyor; aile incelemesine işaretlendi." if status == "conflict"
            else "Kaydedildi, aile onayı bekliyor.")
    return ok(memory_id=mid, durum=status, conflict_with=conflict_with, ozet=ozet)


@srv.tool()
def list_pending() -> dict:
    """Aile onay kuyruğu: bekleyen anılar ve çelişkiler (çelişkiler ayrı)."""
    rows = db.query("SELECT * FROM memories WHERE patient_id=? AND status IN ('pending','conflict') "
                    "ORDER BY created_at", (_pid(),))
    pending, conflicts = [], []
    for m in rows:
        item = _mem_brief(m)
        if m["status"] == "conflict":
            old = db.one("SELECT * FROM memories WHERE id=?", (m["conflict_with"],)) if m["conflict_with"] else None
            item["celisen_onayli"] = _mem_brief(old) if old else None
            conflicts.append(item)
        else:
            pending.append(item)
    return ok(bekleyen=pending, celiskili=conflicts,
              ozet=f"{len(pending)} bekleyen, {len(conflicts)} çelişkili anı.")


@srv.tool(write=True)
def review_memory(memory_id: str, decision: str, note: str | None = None) -> dict:
    """Anıyı değerlendir: decision = approve | reject | supersede (çelişen eski onaylıyı geçersiz kılar)."""
    if decision not in ("approve", "reject", "supersede"):
        return err("invalid", "decision: approve, reject veya supersede olmalı")
    m = db.one("SELECT * FROM memories WHERE id=? AND patient_id=?", (memory_id, _pid()))
    if not m:
        return err("not_found", "anı bulunamadı")
    if m["status"] not in ("pending", "conflict"):
        return err("invalid", f"anı zaten '{m['status']}' durumunda")
    now, by = session.now_iso(), session.current().agent_role
    if decision == "supersede":
        old = db.one("SELECT * FROM memories WHERE id=?", (m["conflict_with"],)) if m["conflict_with"] else None
        if not old:
            return err("invalid", "supersede için çelişen onaylı kayıt yok")
        db.execute("UPDATE memories SET status='superseded', superseded_by=?, reviewed_at=?, reviewed_by=? "
                   "WHERE id=?", (memory_id, now, by, old["id"]))
        new_status = "approved"
    else:
        new_status = "approved" if decision == "approve" else "rejected"
    db.execute("UPDATE memories SET status=?, reviewed_at=?, reviewed_by=? WHERE id=?",
               (new_status, now, by, memory_id))
    if new_status == "approved" and m.get("person_id"):
        db.execute("UPDATE persons SET status='approved' WHERE id=? AND status='pending'", (m["person_id"],))
    return ok(memory_id=memory_id, durum=new_status, note=note,
              ozet={"approve": "Anı onaylandı.", "reject": "Anı reddedildi.",
                    "supersede": "Yeni anı onaylandı, eskisi geçersiz sayıldı."}[decision])


@srv.tool(write=True)
def log_recall(topic: str, outcome: str, detail: str | None = None) -> dict:
    """Hatırlama olayı kaydeder: outcome = remembered | forgot | repeated_question | confused."""
    if outcome not in OUTCOMES:
        return err("invalid", f"outcome şunlardan biri olmalı: {sorted(OUTCOMES)}")
    if not (topic or "").strip():
        return err("invalid", "konu boş")
    eid = db.insert("recall_events", {
        "patient_id": _pid(), "ts": session.now_iso(), "topic": topic.strip(), "outcome": outcome,
        "detail": detail, "conversation_id": session.current().conversation_id})
    return ok(event_id=eid, ozet="Kaydedildi.")


@srv.tool()
def get_forgetting_log(date: str | None = None) -> dict:
    """Günün unutulanları, tekrar eden soruları (sayıyla), hatırlananları ve hatırlama oranı."""
    day = (date or session.today())[:10]
    sonraki = (date_.fromisoformat(day) + timedelta(days=1)).isoformat()
    rows = db.query("SELECT * FROM recall_events WHERE patient_id=? AND ts >= ? AND ts < ? ORDER BY ts",
                    (_pid(), day, sonraki))
    forgot, remembered, repeated, confused = {}, {}, {}, {}
    for r in rows:
        bucket = {"forgot": forgot, "remembered": remembered, "repeated_question": repeated,
                  "confused": confused}[r["outcome"]]
        bucket[r["topic"]] = bucket.get(r["topic"], 0) + 1
    n_ok, n_bad = sum(remembered.values()), sum(forgot.values()) + sum(confused.values())
    rate = round(n_ok / (n_ok + n_bad), 2) if (n_ok + n_bad) else None
    lst = lambda d: [{"konu": k, "sayi": v} for k, v in sorted(d.items(), key=lambda x: -x[1])]
    return ok(tarih=day, unutulanlar=lst(forgot), tekrar_eden_sorular=lst(repeated),
              hatirlananlar=lst(remembered), karisiklik=lst(confused), hatirlama_orani=rate,
              toplam_olay=len(rows),
              ozet=(f"{day}: {len(forgot)} konu unutuldu, {sum(repeated.values())} tekrar soru, "
                    f"{len(remembered)} konu hatırlandı."))


if __name__ == "__main__":
    srv.run()
