from myosa.common import db, embedding, permissions



def test_db_insert_query():
    pid = db.insert("persons", {"patient_id": "p-ayse", "name": "Elif", "relation": "torun"})
    assert db.one("SELECT name FROM persons WHERE id=?", (pid,))["name"] == "Elif"


def test_embedding_similarity():
    a, b, c = embedding.embed("Elif kek yaptı"), embedding.embed("Elif bana kek getirdi"), embedding.embed("ilaç saati sabah")
    assert embedding.cosine(a, b) > embedding.cosine(a, c)


def test_permissions():
    assert permissions.allowed("hasta", "hafiza", "find_person")
    assert not permissions.allowed("hasta", "hafiza", "review_memory")
    assert permissions.allowed("gozetim", "analiz", "get_risk_window")
    assert not permissions.allowed("hasta", "bildirim", "notify_family")


