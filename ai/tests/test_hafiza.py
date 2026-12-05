import json

import pytest

from myosa.common import db
from myosa.mcp_servers.hafiza import server as h
from tests.helpers import call, stdio_server

P = "p-ayse"


def person(name, relation, status="approved"):
    return db.insert("persons", {"patient_id": P, "name": name, "relation": relation, "status": status,
                                 "created_at": "2026-11-10T10:00:00"})


def approved_memory(content, person_id=None):
    from myosa.common.embedding import embed
    return db.insert("memories", {"patient_id": P, "kind": "fact", "content": content, "person_id": person_id,
                                  "status": "approved", "source": "family", "embedding": json.dumps(embed(content)),
                                  "created_at": "2026-11-11T10:00:00"})


def test_find_single_and_relation():
    person("Elif", "torun")
    r = h.find_person("elif")
    assert r["ok"] and r["kisi"]["ad"] == "Elif"
    r = h.find_person("torunum")
    assert r["ok"] and r["kisi"]["ad"] == "Elif"
    assert h.find_person("ELİF")["ok"]


def test_find_ambiguous_and_not_found():
    person("Elif", "torun")
    person("Elif Hanım", "komşu")
    r = h.find_person("elif")
    assert r["error"] == "ambiguous" and len(r["candidates"]) == 2
    assert h.find_person("Zeynep")["error"] == "not_found"


def test_propose_pending_and_new_person():
    r = h.propose_memory("Dün Mehmet bana çay getirdi", person_name="Mehmet", place_name="Bahçe")
    assert r["ok"] and r["durum"] == "pending"
    m = db.one("SELECT * FROM memories WHERE id=?", (r["memory_id"],))
    assert m["source"] == "patient" and json.loads(m["embedding"])
    p = db.one("SELECT * FROM persons WHERE name='Mehmet'")
    assert p["status"] == "pending"
    assert h.find_person("Mehmet")["error"] == "not_found"  # onaysiz kisi aranmaz
    assert h.propose_memory("x", kind="zzz")["error"] == "invalid"


def test_conflict_detection_never_overwrites():
    eid = person("Elif", "torun")
    old = approved_memory("Elif her pazar günü ziyarete gelir", eid)
    r = h.propose_memory("Elif pazar günü ziyarete gelmez", person_name="Elif")
    assert r["durum"] == "conflict" and r["conflict_with"] == old
    assert db.one("SELECT status FROM memories WHERE id=?", (old,))["status"] == "approved"
    # farkli kisi/konu -> celiski degil
    r2 = h.propose_memory("Bahçede çiçekleri suladım")
    assert r2["durum"] == "pending"
    pend = h.list_pending()
    assert len(pend["celiskili"]) == 1 and pend["celiskili"][0]["celisen_onayli"]["id"] == old
    assert len(pend["bekleyen"]) == 1


def test_review_flows():
    eid = person("Elif", "torun")
    old = approved_memory("Elif her pazar günü ziyarete gelir", eid)
    c = h.propose_memory("Elif cuma günü ziyarete gelir", person_name="Elif")
    assert c["durum"] == "conflict"
    r = h.review_memory(c["memory_id"], "supersede")
    assert r["ok"] and r["durum"] == "approved"
    o = db.one("SELECT * FROM memories WHERE id=?", (old,))
    assert o["status"] == "superseded" and o["superseded_by"] == c["memory_id"]
    # approve yeni kisi
    n = h.propose_memory("Mehmet komşumuz", person_name="Mehmet")
    assert h.review_memory(n["memory_id"], "approve")["ok"]
    assert db.one("SELECT status FROM persons WHERE name='Mehmet'")["status"] == "approved"
    # reject
    x = h.propose_memory("Bir şey")
    assert h.review_memory(x["memory_id"], "reject")["durum"] == "rejected"
    assert h.review_memory(x["memory_id"], "approve")["error"] == "invalid"
    assert h.review_memory(x["memory_id"], "bad")["error"] == "invalid"
    assert h.review_memory("yok", "approve")["error"] == "not_found"
    y = h.propose_memory("Başka bir şey")
    assert h.review_memory(y["memory_id"], "supersede")["error"] == "invalid"


def test_context_and_search():
    eid = person("Elif", "torun")
    approved_memory("Elif ile parkta ördekleri izledik", eid)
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
    h.log_recall("Elif'in ziyareti", "forgot")
    h.log_recall("Kahvaltı", "remembered")
    h.log_recall("Elif nerede?", "repeated_question")
    h.log_recall("Elif nerede?", "repeated_question")
    h.log_recall("Elif nerede?", "repeated_question")
    assert h.log_recall("x", "bogus")["error"] == "invalid"
    r = h.get_forgetting_log()
    assert r["tekrar_eden_sorular"] == [{"konu": "Elif nerede?", "sayi": 3}]
    assert r["unutulanlar"][0]["konu"] == "Elif'in ziyareti"
    assert r["hatirlama_orani"] == 0.5
    assert h.get_forgetting_log("2020-01-01")["toplam_olay"] == 0


def test_role_forbidden(as_role):
    r = h.propose_memory("Bir anı")
    as_role("hasta")
    assert h.review_memory(r["memory_id"], "approve")["error"] == "forbidden"
    assert h.list_pending()["error"] == "forbidden"
    assert h.find_person("x")["error"] == "not_found"
    as_role("aile")
    assert h.review_memory(r["memory_id"], "approve")["ok"]


@pytest.mark.asyncio
async def test_stdio_hasta():
    person("Elif", "torun")
    async with stdio_server("hafiza", role="hasta") as s:
        names = {t.name for t in await s.list_tools()}
        assert "find_person" in names
        res = await call(s, "find_person", {"name": "torunum"})
        assert res["ok"] and res["kisi"]["ad"] == "Elif"
        res = await call(s, "review_memory", {"memory_id": "x", "decision": "approve"})
        assert res["error"] == "forbidden"
