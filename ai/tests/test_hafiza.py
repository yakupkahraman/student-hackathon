import json

import pytest

from myosa.common import db
from myosa.mcp_servers.hafiza import server as h
from myosa.mcp_servers.hafiza.kisiler import kisileri_esitle
from tests.conftest import PATIENT_ID as P
from tests.helpers import call, stdio_server


def person(name, relation, status="approved"):
    return db.insert("persons", {"patient_id": P, "name": name, "relation": relation, "status": status,
                                 "created_at": "2026-11-10T10:00:00"})


def approved_memory(content, person_id=None):
    from myosa.common.embedding import embed
    return db.insert("memories", {"patient_id": P, "kind": "fact", "content": content, "person_id": person_id,
                                  "status": "approved", "source": "family", "embedding": json.dumps(embed(content)),
                                  "created_at": "2026-11-11T10:00:00"})


def test_profil_kisileri_esitlenir():
    r = kisileri_esitle()
    assert r["eklenen"] == 4 and r["degisti"]
    rows = {p["name"]: p for p in db.query("SELECT * FROM persons WHERE patient_id=?", (P,))}
    assert set(rows) == {"Ahmet", "Zeynep", "Deniz", "Mehmet"}
    assert all(p["source"] == "profil" and p["status"] == "approved" for p in rows.values())
    assert rows["Ahmet"]["relation"] == "oğlu" and rows["Mehmet"]["relation"] == "eşi"
    assert rows["Mehmet"]["deceased"] == 1 and "anlatmak" in rows["Mehmet"]["note"]
    assert rows["Deniz"]["deceased"] == 0 and rows["Deniz"]["note"] is None
    # ikinci cagri: degisiklik yok, satir sayisi ayni
    assert kisileri_esitle()["degisti"] is False
    assert db.one("SELECT COUNT(*) n FROM persons")["n"] == 4


def test_esitle_profilden_cikani_pasifler_ve_yeniyi_ekler():
    kisileri_esitle()
    import json
    satir = db.one("SELECT profil FROM hastalar WHERE id=?", (P,))
    profil = json.loads(satir["profil"])
    profil["aile"] = [a for a in profil["aile"] if a["ad"] != "Zeynep"] + [{"ad": "Selin", "yakinlik": "gelini"}]
    db.execute("UPDATE hastalar SET profil=? WHERE id=?", (json.dumps(profil, ensure_ascii=False), P))
    r = kisileri_esitle()
    assert r["eklenen"] == 1 and r["pasiflenen"] == 1
    assert db.one("SELECT status FROM persons WHERE name='Zeynep'")["status"] == "pasif"
    assert h.find_person("Zeynep")["error"] == "not_found"


def test_find_single_and_relation():
    r = h.find_person("deniz")
    assert r["ok"] and r["kisi"]["ad"] == "Deniz" and r["vefat"] is False
    r = h.find_person("torunum")
    assert r["ok"] and r["kisi"]["ad"] == "Deniz"
    assert h.find_person("DENİZ")["ok"]
    assert h.find_person("oğlum")["kisi"]["ad"] == "Ahmet"


def test_find_vefat_eden():
    r = h.find_person("Mehmet")
    assert r["ok"] and r["vefat"] is True and r["kisi"]["iliski"] == "eşi"
    assert "Mehmet Bey'i çok sevdiğini" in r["sorulursa"]
    assert "vefat" in r["ozet"] and r["sorulursa"] in r["ozet"]
    assert h.find_person("eşim")["kisi"]["ad"] == "Mehmet"
    ctx = h.get_person_context(r["kisi"]["id"])
    assert ctx["vefat"] is True and "vefat" in ctx["ozet"]


def test_eski_demo_kisileri_yok():
    assert h.find_person("Elif")["error"] == "not_found"
    assert h.find_person("oğlum")["kisi"]["ad"] == "Ahmet"        # eski demoda oglu Mehmet'ti
    assert h.find_person("torunum")["kisi"]["ad"] == "Deniz"


def test_find_ambiguous_and_not_found():
    person("Deniz Hanım", "komşu")
    r = h.find_person("deniz")
    assert r["error"] == "ambiguous" and len(r["candidates"]) == 2
    assert h.find_person("Hatice")["error"] == "not_found"


def test_propose_pending_and_new_person():
    r = h.propose_memory("Dün Hatice bana çay getirdi", person_name="Hatice", place_name="Bahçe")
    assert r["ok"] and r["durum"] == "pending"
    m = db.one("SELECT * FROM memories WHERE id=?", (r["memory_id"],))
    assert m["source"] == "patient" and json.loads(m["embedding"]) and m["place_name"] == "Bahçe"
    p = db.one("SELECT * FROM persons WHERE name='Hatice'")
    assert p["status"] == "pending" and p["source"] == "hasta"
    assert h.find_person("Hatice")["error"] == "not_found"  # onaysiz kisi aranmaz
    assert h.propose_memory("x", kind="zzz")["error"] == "invalid"
    # profildeki kisi yeni kisi olarak tekrar eklenmez
    h.propose_memory("Deniz bana resim yaptı", person_name="Deniz")
    assert db.one("SELECT COUNT(*) n FROM persons WHERE name='Deniz'")["n"] == 1


def test_conflict_detection_never_overwrites():
    eid = h.find_person("Zeynep")["kisi"]["id"]
    old = approved_memory("Zeynep her pazar günü ziyarete gelir", eid)
    r = h.propose_memory("Zeynep pazar günü ziyarete gelmez", person_name="Zeynep")
    assert r["durum"] == "conflict" and r["conflict_with"] == old
    assert db.one("SELECT status FROM memories WHERE id=?", (old,))["status"] == "approved"
    # farkli kisi/konu -> celiski degil
    r2 = h.propose_memory("Bahçede çiçekleri suladım")
    assert r2["durum"] == "pending"
    pend = h.list_pending()
    assert len(pend["celiskili"]) == 1 and pend["celiskili"][0]["celisen_onayli"]["id"] == old
    assert len(pend["bekleyen"]) == 1


def test_review_flows():
    eid = h.find_person("Zeynep")["kisi"]["id"]
    old = approved_memory("Zeynep her pazar günü ziyarete gelir", eid)
    c = h.propose_memory("Zeynep cuma günü ziyarete gelir", person_name="Zeynep")
    assert c["durum"] == "conflict"
    r = h.review_memory(c["memory_id"], "supersede")
    assert r["ok"] and r["durum"] == "approved"
    o = db.one("SELECT * FROM memories WHERE id=?", (old,))
    assert o["status"] == "superseded" and o["superseded_by"] == c["memory_id"]
    # approve yeni kisi
    n = h.propose_memory("Hatice komşumuz", person_name="Hatice")
    assert h.review_memory(n["memory_id"], "approve")["ok"]
    assert db.one("SELECT status FROM persons WHERE name='Hatice'")["status"] == "approved"
    # reject
    x = h.propose_memory("Bir şey")
    assert h.review_memory(x["memory_id"], "reject")["durum"] == "rejected"
    assert h.review_memory(x["memory_id"], "approve")["error"] == "invalid"
    assert h.review_memory(x["memory_id"], "bad")["error"] == "invalid"
    assert h.review_memory("yok", "approve")["error"] == "not_found"
    y = h.propose_memory("Başka bir şey")
    assert h.review_memory(y["memory_id"], "supersede")["error"] == "invalid"


def test_context_and_search():
    eid = h.find_person("Deniz")["kisi"]["id"]
    approved_memory("Deniz ile parkta ördekleri izledik", eid)
    approved_memory("Çay şekersiz içilir")
    ctx = h.get_person_context(eid)
    assert ctx["ok"] and len(ctx["anilar"]) == 1
    s = h.search_memories("parkta ördek")
    assert s["ok"] and "ördek" in s["sonuclar"][0]["icerik"]
    assert h.get_person_context("nope")["error"] == "not_found"


def test_audit_log_on_writes():
    r = h.propose_memory("Bir anı")
    h.review_memory(r["memory_id"], "approve")
    h.log_recall("ilaç saati", "forgot")
    rows = db.query("SELECT tool FROM audit_log WHERE server='hafiza'")
    assert {x["tool"] for x in rows} == {"propose_memory", "review_memory", "log_recall"}
    h.list_pending()
    assert db.one("SELECT COUNT(*) c FROM audit_log")["c"] == 3


def test_forgetting_log():
    h.log_recall("Deniz'in ziyareti", "forgot")
    h.log_recall("Kahvaltı", "remembered")
    h.log_recall("Deniz nerede?", "repeated_question")
    h.log_recall("Deniz nerede?", "repeated_question")
    h.log_recall("Deniz nerede?", "repeated_question")
    assert h.log_recall("x", "bogus")["error"] == "invalid"
    r = h.get_forgetting_log()
    assert r["tekrar_eden_sorular"] == [{"konu": "Deniz nerede?", "sayi": 3}]
    assert r["unutulanlar"][0]["konu"] == "Deniz'in ziyareti"
    assert r["hatirlama_orani"] == 0.5
    assert h.get_forgetting_log("2020-01-01")["toplam_olay"] == 0


def test_role_forbidden(as_role):
    r = h.propose_memory("Bir anı")
    as_role("hasta")
    assert h.review_memory(r["memory_id"], "approve")["error"] == "forbidden"
    assert h.list_pending()["error"] == "forbidden"
    assert h.find_person("x")["error"] == "not_found"
    assert h.find_person("Mehmet")["vefat"] is True
    as_role("aile")
    assert h.review_memory(r["memory_id"], "approve")["ok"]


@pytest.mark.asyncio
async def test_stdio_hasta():
    async with stdio_server("hafiza", role="hasta") as s:
        names = {t.name for t in await s.list_tools()}
        assert "find_person" in names
        res = await call(s, "find_person", {"name": "torunum"})
        assert res["ok"] and res["kisi"]["ad"] == "Deniz"
        res = await call(s, "find_person", {"name": "Mehmet"})
        assert res["ok"] and res["vefat"] is True and res["sorulursa"]
        res = await call(s, "review_memory", {"memory_id": "x", "decision": "approve"})
        assert res["error"] == "forbidden"
