from myosa.common import db
from myosa.mcp_servers.kocluk import server as k
from myosa.data.guidance import GUIDANCE
from tests.conftest import PATIENT_ID
from tests.helpers import call, stdio_server


def _strat(name, tried, succ):
    db.insert("strategies", {"patient_id": PATIENT_ID, "name": name, "tried": tried, "succeeded": succ})


def test_scores_order_and_explore():
    _strat("Eski şarkılar", 14, 12)
    _strat("Tartışmak", 6, 1)
    _strat("Çay ikramı", 10, 5)
    _strat("Dikiş kutusu", 0, 0)
    r = k.get_strategy_scores()
    assert r["ok"]
    names = [s["yontem"] for s in r["skorlar"]]
    assert names[0] == "Eski şarkılar" and names[-1] == "Tartışmak"
    assert r["skorlar"][0]["basari_orani"] == round(13 / 16, 3)
    assert r["dene_bunu"]["yontem"] == "Dikiş kutusu"


def test_scores_empty():
    assert k.get_strategy_scores()["error"] == "insufficient_data"


def test_record_outcome_creates_and_updates():
    r = k.record_strategy_outcome("Yeni yöntem", worked=True, note="işe yaradı")
    assert r["ok"] and r["yeni_yontem"] and r["denenen"] == 1 and r["ise_yarayan"] == 1
    r = k.record_strategy_outcome("yeni yöntem", worked=False)
    assert not r["yeni_yontem"] and r["denenen"] == 2 and r["ise_yarayan"] == 1
    r = k.record_strategy_outcome("Yeni yöntem")          # sonuc bilinmiyor
    assert r["denenen"] == 2 and r["sonuc_bilinmiyor"]
    assert db.one("SELECT COUNT(*) n FROM strategy_outcomes")["n"] == 3
    assert db.one("SELECT COUNT(*) n FROM audit_log WHERE tool='record_strategy_outcome'")["n"] == 3


def test_strateji_adlari_buyuk_kucuk_harf_duyarsiz():
    _strat("Zeki Müren şarkıları", 3, 2)
    r = k.record_strategy_outcome("ZEKİ MÜREN ŞARKILARI", worked=True)
    assert not r["yeni_yontem"] and r["denenen"] == 4 and r["ise_yarayan"] == 3


def test_rehber_metinlerinde_teshis_dili_yok():
    metin = " ".join(g["title"] + " " + g["content"] for g in GUIDANCE).lower()
    for yasak in ("teşhis", "tarama", "tedavi"):
        assert yasak not in metin
    assert any("vefat" in g["tags"] for g in GUIDANCE)


def test_search_guidance_and_dice():
    r = k.search_guidance("akşam huzursuzluk gün batımı")
    assert r["ok"] and 1 <= len(r["sonuclar"]) <= 3 and r["sonuclar"][0]["kaynak"]
    r = k.search_guidance("kaybolma dolaşma dışarı çıkmak")
    assert "kaybolma" in r["sonuclar"][0]["baslik"].lower() or "dışarı" in r["sonuclar"][0]["baslik"].lower()
    assert k.search_guidance("  ")["error"] == "invalid"
    assert "vefat" in k.search_guidance("vefat eden eşini soruyor")["sonuclar"][0]["baslik"].lower()
    assert [a["adim"][0] for a in k.get_dice_template()["adimlar"]] == ["D", "I", "C", "E"]


async def test_stdio_gozetim_role():
    _strat("Eski şarkılar", 4, 3)
    async with stdio_server("kocluk", role="gozetim") as s:
        r = await call(s, "get_strategy_scores", {})
        assert r["ok"] and r["skorlar"][0]["yontem"] == "Eski şarkılar"
        r = await call(s, "search_guidance", {"query": "akşam"})
        assert r["error"] == "forbidden"
