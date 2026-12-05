import asyncio

from myosa.common import db
from myosa.mcp_servers.konum import server as srv
from tests.conftest import PATIENT_ID
from tests.helpers import call, stdio_server

LAT, LON = 41.0478, 29.0083      # demo ev (yaricap 150 m)
KUZEY = 0.0030                   # ~334 m


def loc(ts, dlat=0.0, dlon=0.0, yer=None):
    db.insert("konumlar", {"hasta_id": PATIENT_ID, "zaman": f"2026-12-05T{ts}", "enlem": LAT + dlat,
                           "boylam": LON + dlon, "bilinen_yer": yer})


def test_evde():
    loc("16:40:00", 0.0005)
    r = srv.get_current_location()
    assert r["ok"] and r["guvenli_bolgede"] and r["bolge"] == "Ev" and r["evden_uzaklik_m"] < 100
    assert srv.check_safe_zone()["guvenli_bolgede"] is True


def test_ikinci_guvenli_bolge_icinde_sayilir():
    loc("16:40:00", -0.0049, -0.0028)       # Beşiktaş Çarşı merkezi (izinli 08-19)
    r = srv.check_safe_zone()
    assert r["guvenli_bolgede"] is True and r["bolge"] == "Beşiktaş Çarşı"
    assert r["evden_uzaklik_m"] > 400


def test_izinli_saat_disi_bolge_sayilmaz(monkeypatch):
    monkeypatch.setenv("REFAKAT_NOW", "2026-12-05T20:00:00")
    loc("19:30:00", -0.0049, -0.0028)       # Çarşı 19:00'da kapandı
    assert srv.check_safe_zone()["guvenli_bolgede"] is False


def test_disarida_ve_rota():
    loc("15:00:00")
    for t in ("16:00:00", "16:30:00", "16:40:00"):
        loc(t, KUZEY * 1.5, -0.01)          # Yıldız Parkı'ndan da uzak
    c = srv.check_safe_zone()
    assert c["guvenli_bolgede"] is False and c["disarida_m"] > 100
    assert c["disarida_dakika"] == 45
    r = srv.get_route_home()
    assert "metre" in r["metin"] and "Örnek Sokak'a" in r["metin"]
    assert r["aileyi_ara"] is False


def test_rota_yon_ve_uzak():
    loc("16:40:00", -KUZEY, -KUZEY * 1.3)  # ev kuzeydoğuda
    assert srv.get_route_home()["yon"] == "kuzeydoğu"
    loc("16:44:00", 0.02)  # ~2.2 km
    r = srv.get_route_home()
    assert r["aileyi_ara"] is True and "Ailenden" in r["metin"]


def test_olaylar():
    loc("09:00:00")
    loc("10:00:00", KUZEY * 2, -0.01)
    loc("11:00:00", KUZEY * 2, -0.01)
    loc("12:00:00", 0.0002)
    loc("14:00:00", KUZEY * 3, -0.01)
    loc("16:40:00", KUZEY * 3, -0.01)
    loc("18:00:00", 0.0)  # gelecek: şimdiden sonra, sayılmaz
    e = srv.get_location_events()
    assert [x["tur"] for x in e["olaylar"]] == ["cikis", "donus", "cikis"]
    assert e["su_an_disarida"] is True and e["konum_sayisi"] == 6


def test_veri_yok():
    assert srv.get_current_location()["error"] == "insufficient_data"


def test_stdio():
    loc("16:40:00", KUZEY * 1.5, -0.01)

    async def go():
        async with stdio_server("konum", role="gozetim") as s:
            r = await call(s, "check_safe_zone", {})
            assert r["ok"] and r["guvenli_bolgede"] is False
            r = await call(s, "get_route_home", {})
            assert r["error"] == "forbidden"  # gozetim rolunde yok
    asyncio.run(go())
