from myosa.common import config, db, kaynak
from myosa.mcp_servers.bildirim import server as b
from tests.conftest import PATIENT_ID
from tests.helpers import call, stdio_server


def _ai_bildirim(ts, seviye="sari"):
    db.insert("bildirimler", {"hasta_id": PATIENT_ID, "seviye": seviye, "kaynak": "ai", "sinyal": "ai_gozetim",
                              "baslik": "eski", "metin": "eski", "olusturuldu": ts})


def test_speak_sohbet_icinde_yalniz_metin_doner():
    r = b.speak_to_patient("Çay hazır", calm_mode=True)
    assert r["ok"] and r["calm_mode"] and r["teslim"] == "sohbet" and r["message"] == "Çay hazır"
    assert db.query("SELECT * FROM hasta_ciktilari") == []


def test_speak_ekrana_yazar(monkeypatch):
    monkeypatch.delenv("REFAKAT_CONVERSATION_ID")
    r = b.speak_to_patient("Sakin ol", calm_mode=True)
    assert r["teslim"] == "ekran" and r["cikti_id"]
    b.speak_to_patient("Su iç")
    assert [x["tur"] for x in db.query("SELECT tur FROM hasta_ciktilari ORDER BY olusturuldu, tur")] == ["hatirlatma", "sakinlestirme"]
    assert b.speak_to_patient("  ")["error"] == "invalid"


def test_list_notifications_aile_ve_hasta(monkeypatch):
    monkeypatch.delenv("REFAKAT_CONVERSATION_ID")
    b.speak_to_patient("Çay hazır")
    b.notify_family("Biraz huzursuz", level="info")
    n = b.list_notifications()["notifications"]
    assert {(x["audience"], x["message"]) for x in n} == {("patient", "Çay hazır"), ("family", "Biraz huzursuz")}
    assert b.list_notifications(since="2026-12-06T00:00:00")["count"] == 0


def test_emergency_yalniz_kural(as_role):
    for role in ("gozetim", "sistem"):
        as_role(role)
        r = b.notify_family("Acil", level="emergency")
        assert not r["ok"] and r["error"] == "forbidden"
    assert db.query("SELECT * FROM acil_olaylari") == [] and db.query("SELECT * FROM bildirimler") == []
    as_role("kural")
    r = b.notify_family("Düştü gibi", level="emergency")
    assert r["ok"] and r["yeni"] is True
    ao = db.one("SELECT tetikleyici, kanit FROM acil_olaylari")
    assert ao["tetikleyici"] == "ai" and "Düştü gibi" in ao["kanit"]
    assert b.notify_family("tekrar", level="emergency")["yeni"] is False   # acik olay varsa yenisi acilmaz


def test_ai_kirmizi_yazamaz():
    assert b.notify_family("x", level="kirmizi")["error"] == "invalid"
    for i in range(3):
        b.notify_family(f"bilgi {i}", level="warning" if i else "info")
    assert {r["seviye"] for r in db.query("SELECT seviye FROM bildirimler")} <= {"sari", "turuncu"}
    try:
        kaynak.bildirim_yaz("kirmizi", "x", "x", "x")
        assert False
    except ValueError:
        pass


def test_seviye_eslemesi_ve_baslik():
    uzun = "Bugün öğleden sonra parkta biraz gezindi ve eve dönerken yolu bir an kaybetti ama sonra buldu"
    b.notify_family(uzun, level="warning")
    b.notify_family("Sakin bir gün", level="info")
    rows = {r["metin"]: r for r in db.query("SELECT * FROM bildirimler")}
    assert rows[uzun]["seviye"] == "turuncu" and rows["Sakin bir gün"]["seviye"] == "sari"
    assert all(r["kaynak"] == "ai" and r["sinyal"] == "ai_gozetim" for r in rows.values())
    assert len(rows[uzun]["baslik"]) <= 61 and rows[uzun]["baslik"].endswith("…")


def test_rate_limit_dorduncu_yazilmaz():
    for i in range(3):
        assert b.notify_family(f"bilgi {i}")["ok"]
    r = b.notify_family("bilgi 4", level="warning")
    assert r["error"] == "rate_limited"
    assert db.one("SELECT COUNT(*) AS n FROM bildirimler")["n"] == 3


def test_rate_limit_penceresi_dolar():
    for _ in range(3):
        _ai_bildirim("2026-12-05T15:00:00")
    assert b.notify_family("yeni")["ok"]


def test_ayni_mesaj_tekrar_yazilmaz():
    assert b.notify_family("aynı")["status"] == "sent"
    assert b.notify_family("aynı")["duplicate"] is True
    assert db.one("SELECT COUNT(*) AS n FROM bildirimler")["n"] == 1


def test_invalid_level():
    assert b.notify_family("x", level="panic")["error"] == "invalid"


def test_schedule_reminder_fixed_and_duplicate():
    r = b.schedule_reminder("medication", "İlaç", "21:00")
    assert r["ok"] and r["fixed"] is True
    r2 = b.schedule_reminder("medication", "İlaç tekrar", "21:00")
    assert r2["ok"] and r2["duplicate"] and r2["reminder_id"] == r["reminder_id"]
    assert len(db.query("SELECT * FROM reminders")) == 1
    r3 = b.schedule_reminder("water", "Su", "17:00")
    assert r3["fixed"] is False
    assert b.schedule_reminder("water", "x", "bozuk")["error"] == "invalid"


def test_teslim_et_bekleyen_hatirlatmalar():
    b.schedule_reminder("water", "Su içme vakti", "16:00")
    b.schedule_reminder("walk", "Yürüyüş", "18:00")
    r = b.teslim_et_bekleyen_hatirlatmalar()           # simdi = 16:45
    assert r["ok"] and r["teslim_edilen"] == 1 and r["hatirlatmalar"][0]["message"] == "Su içme vakti"
    cikti = db.query("SELECT tur, metin FROM hasta_ciktilari")
    assert cikti == [{"tur": "hatirlatma", "metin": "Su içme vakti"}]
    assert b.teslim_et_bekleyen_hatirlatmalar()["teslim_edilen"] == 0   # ikinci kez teslim edilmez
    assert b.teslim_et_bekleyen_hatirlatmalar("2026-12-05T18:30:00")["teslim_edilen"] == 1
    assert {x["status"] for x in db.query("SELECT status FROM reminders")} == {"delivered"}


def test_cikti_teshis_dili_yok():
    b.notify_family("Biraz huzursuz, sakinleştirdim")
    s = str(b.list_notifications()).lower()
    assert not any(w in s for w in ("teşhis", "tarama", "tedavi"))


async def test_stdio_bildirim():
    async with stdio_server("bildirim", role="gozetim") as s:
        r = await call(s, "notify_family", {"message": "selam", "level": "emergency"})
        assert r["error"] == "forbidden"
        r = await call(s, "notify_family", {"message": "selam", "level": "info"})
        assert r["ok"]
        r = await call(s, "list_notifications", {})
        assert r["error"] == "forbidden"  # gozetim rolunun izin listesinde yok
    assert len(db.query("SELECT * FROM bildirimler")) == 1
