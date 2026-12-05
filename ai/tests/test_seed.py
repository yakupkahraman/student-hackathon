import ast
import re
from pathlib import Path

from myosa.common import config, db, kaynak
from myosa.data import wearable_sim
from myosa.data.seed import KOHORT_ONEK, main, seed_ai
from myosa.mcp_servers.analiz import server as analiz
from tests.conftest import PATIENT_ID

AI_TABLOLARI = ["persons", "memories", "recall_events", "observations", "vitals", "sleep_sessions", "strategies",
                "strategy_outcomes", "guidance", "cohort_patients", "research_consent", "messages", "reminders"]


def _ortak_tablolar() -> list[str]:
    return re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", config.ORTAK_SCHEMA_PATH.read_text(encoding="utf-8"))


def _ortak_ozet() -> dict:
    return {t: sorted(map(str, (tuple(r.values()) for r in db.query(f"SELECT * FROM {t}")))) for t in _ortak_tablolar()}


def _ai_sayilari() -> dict:
    return {t: db.one(f"SELECT COUNT(*) n FROM {t}")["n"] for t in AI_TABLOLARI}


def test_seed_sayilari():
    c = seed_ai()
    assert c["cohort_patients"] == 20 and c["research_consent"] == 20
    assert db.one("SELECT COUNT(*) n FROM research_consent WHERE consent=1")["n"] == 20
    assert c["guidance"] >= 15
    assert db.one("SELECT COUNT(*) n FROM vitals WHERE patient_id=?", (PATIENT_ID,))["n"] > 1500
    gun = db.query("SELECT DISTINCT substr(ts,1,10) d FROM observations WHERE patient_id=?", (PATIENT_ID,))
    assert len(gun) >= 21
    assert db.one("SELECT MAX(ts) m FROM vitals WHERE patient_id=?", (PATIENT_ID,))["m"] <= "2026-12-05T16:45:00"
    assert db.one("SELECT COUNT(*) n FROM observations WHERE kind='wandering' AND patient_id=?", (PATIENT_ID,))["n"] == 1
    onayli = db.one("SELECT COUNT(*) n FROM memories WHERE patient_id=? AND status='approved'", (PATIENT_ID,))["n"]
    bekleyen = db.one("SELECT COUNT(*) n FROM memories WHERE patient_id=? AND status IN ('pending','conflict')",
                      (PATIENT_ID,))["n"]
    assert onayli >= 10 and bekleyen >= 3


def test_seed_profille_tutarli():
    seed_ai()
    adlar = {p["name"]: p for p in db.query("SELECT * FROM persons WHERE patient_id=?", (PATIENT_ID,))}
    assert {"Ahmet", "Zeynep", "Deniz", "Mehmet"} <= set(adlar)
    assert adlar["Mehmet"]["deceased"] == 1 and adlar["Mehmet"]["note"]
    yontemler = {s["name"] for s in db.query("SELECT name FROM strategies WHERE patient_id=?", (PATIENT_ID,))}
    assert set(kaynak.sakinlestirenler()) <= yontemler
    # eski demo kisileri, ilac adlari ve yerler kalmamali
    metin = " ".join(r["content"] for r in db.query("SELECT content FROM memories")) + " " + " ".join(
        r["topic"] for r in db.query("SELECT topic FROM recall_events"))
    for eski in ("Elif", "Kan basıncı", "Hafıza ilacı", "Çınar"):
        assert eski not in metin
    assert "Mehmet Bey" in metin and "Beşiktaş" in metin and "Yıldız Parkı" in metin and "terzilik" in metin


def test_seed_aksam_kumesi_ve_risk_penceresi():
    seed_ai()
    ev = db.one("SELECT COUNT(*) n FROM observations WHERE patient_id=? AND kind='agitation' "
                "AND substr(ts,12,2) BETWEEN '17' AND '20'", (PATIENT_ID,))["n"]
    tot = db.one("SELECT COUNT(*) n FROM observations WHERE patient_id=? AND kind='agitation'", (PATIENT_ID,))["n"]
    assert ev / tot > 0.7
    w = analiz.get_risk_window()
    assert w["kaynak"] == "kisisel_veri" and (w["baslangic"], w["bitis"]) == ("17:00", "21:00")
    hr_erken = db.one("SELECT AVG(heart_rate) a FROM vitals WHERE patient_id=? AND ts BETWEEN "
                      "'2026-12-05T13:00' AND '2026-12-05T15:59'", (PATIENT_ID,))["a"]
    hr_gec = db.one("SELECT AVG(heart_rate) a FROM vitals WHERE patient_id=? AND ts BETWEEN "
                    "'2026-12-05T16:20' AND '2026-12-05T16:45'", (PATIENT_ID,))["a"]
    assert hr_gec > hr_erken + 5
    assert analiz.get_current_risk()["risk"] > 0.4


def test_seed_iki_kez_ayni_satir_sayilari():
    c1 = seed_ai()
    s1 = _ai_sayilari()
    c2 = seed_ai()
    assert c1 == c2 and s1 == _ai_sayilari()
    assert s1["cohort_patients"] == 20 and s1["research_consent"] == 20


def test_seed_kohort_oneki_ve_baska_hasta_verisi_silinmez():
    db.execute("INSERT INTO observations (id, patient_id, ts, kind) VALUES ('x1','baska-hasta','2026-12-01T10:00:00','mood')")
    seed_ai()
    seed_ai(research_patients=6)
    assert db.one("SELECT COUNT(*) n FROM observations WHERE id='x1'")["n"] == 1
    assert db.one("SELECT COUNT(*) n FROM cohort_patients WHERE id LIKE ?", (KOHORT_ONEK + "%",))["n"] == 6
    assert db.one("SELECT COUNT(*) n FROM research_consent WHERE patient_id LIKE ?", (KOHORT_ONEK + "%",))["n"] == 6


def test_seed_public_tablolara_yazmaz():
    once = _ortak_ozet()
    assert once["hastalar"] and once["ilac_saatleri"]
    seed_ai()
    seed_ai()
    assert _ortak_ozet() == once


def test_seed_hasta_yoksa_hata():
    import pytest
    with pytest.raises(RuntimeError):
        seed_ai("00000000-0000-4000-b000-0000000000ff")


def test_cli_sqlite_ortak_demo_ve_ai(capsys):
    assert main([]) == 0
    assert "ai tabloları dolduruldu" in capsys.readouterr().out
    assert db.one("SELECT COUNT(*) n FROM vitals")["n"] > 1500
    assert main(["--yalnizca-ai"]) == 0


def test_wearable_sim():
    seed_ai()
    rows = wearable_sim.simulate(PATIENT_ID, "2026-12-05T17:00:00", 20, "rising")
    assert len(rows) == 20 and rows[-1]["heart_rate"] > rows[0]["heart_rate"] + 15
    assert db.one("SELECT COUNT(*) n FROM vitals WHERE ts >= '2026-12-05T17:00:00'")["n"] == 20
    assert max(r["heart_rate"] for r in wearable_sim.simulate(PATIENT_ID, "2026-12-05T18:00:00", 20, "spike")) > 100


# --- tasinabilir SQL denetimi ------------------------------------------------------------------

SQLITE_OZEL = re.compile(r"\b(date|datetime|time|strftime|julianday|json_extract|ifnull|group_concat|randomblob)\s*\(|"
                         r"INSERT\s+OR\s|REPLACE\s+INTO|\browid\b|PRAGMA", re.I)
SQL_KOKU = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE)\b")
DOSYALAR = (["mcp_servers/%s/%s" % (s, f) for s in ("hafiza", "kocluk", "analiz", "giyilebilir", "arastirma")
             for f in ("server.py",)]
            + ["mcp_servers/hafiza/kisiler.py", "mcp_servers/analiz/metrics.py",
               "data/seed.py", "data/wearable_sim.py", "data/guidance.py", "data/toplu.py"])


def _sql_metinleri(yol: Path):
    for node in ast.walk(ast.parse(yol.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and SQL_KOKU.search(node.value):
            yield node.value


def test_sql_sqlite_ozel_fonksiyon_icermez():
    kok = Path(config.PKG_ROOT)
    bulunan = []
    for d in DOSYALAR:
        yol = kok / d
        assert yol.exists(), d
        for sql in _sql_metinleri(yol):
            if SQLITE_OZEL.search(sql):
                bulunan.append((d, sql))
    assert not bulunan, bulunan


def test_teshis_dili_yok():
    kok = Path(config.PKG_ROOT)
    for d in DOSYALAR:
        metin = (kok / d).read_text(encoding="utf-8").lower()
        for yasak in ("teşhis", "tarama", "tedavi"):
            assert yasak not in metin, (d, yasak)
