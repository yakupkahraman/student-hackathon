import json

from myosa.common import db
from myosa.data.seed import seed
from myosa.mcp_servers.arastirma import server as a
from tests.helpers import call, stdio_server


def _seed(tmp):
    seed()
    db.reset_connection()


def test_export_is_anonymous_and_k_anonymous():
    _seed(None)
    r = a.export_anonymized_cohort()
    assert r["ok"] and r["hasta_sayisi"] == 21
    blob = json.dumps(r, ensure_ascii=False)
    for bad in ("p-ayse", "r-001", "Ayşe", "Anonim", "A.T."):
        assert bad not in blob
    bands = [x["yas_araligi"] for x in r["kayitlar"]]
    assert all(b == "gizli" or b.count("-") == 1 for b in bands)
    for b in set(bands) - {"gizli"}:
        assert bands.count(b) >= 5
    assert r["yas_gizlenen_kayit"] == bands.count("gizli") > 0
    assert len({x["kohort_id"] for x in r["kayitlar"]}) == 21


def test_only_consenting_patients():
    _seed(None)
    db.execute("UPDATE research_consent SET consent=0 WHERE patient_id IN ('r-001','r-002')")
    assert a.export_anonymized_cohort()["hasta_sayisi"] == 19


def test_cluster_names_and_sizes():
    _seed(None)
    r = a.cluster_patients(3)
    assert r["ok"]
    assert {g["grup"] for g in r["gruplar"]} == {"akşam ağırlıklı", "kaybolma eğilimli", "hafıza ağırlıklı"}
    assert sum(g["uye_sayisi"] for g in r["gruplar"]) == 21
    assert all(g["uye_sayisi"] >= 5 for g in r["gruplar"])
    assert r == a.cluster_patients(3)                      # deterministik


def test_insights_strategies():
    _seed(None)
    r = a.get_cohort_insights()
    by = {g["grup"]: g for g in r["gruplar"]}
    assert by["akşam ağırlıklı"]["en_basarili_yontemler"][0]["yontem"] == "Eski şarkılar"
    assert by["kaybolma eğilimli"]["en_basarili_yontemler"][0]["yontem"] == "Birlikte yürüyüş"
    assert by["hafıza ağırlıklı"]["en_basarili_yontemler"][0]["yontem"] == "Fotoğraf albümü"


def test_small_group_suppressed():
    _seed(None)
    assert a.cluster_patients(6)["gizlenen_grup_sayisi"] >= 1


def test_too_few_patients():
    assert a.export_anonymized_cohort()["error"] == "insufficient_data"


async def test_stdio_arastirma_role(refakat_env):
    seed()
    async with stdio_server("arastirma", role="arastirma") as s:
        r = await call(s, "cluster_patients", {"k": 3})
        assert r["ok"] and len(r["gruplar"]) == 3
    async with stdio_server("arastirma", role="hasta") as s:
        assert (await call(s, "cluster_patients", {}))["error"] == "forbidden"
