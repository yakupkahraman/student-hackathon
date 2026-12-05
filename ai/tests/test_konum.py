import asyncio

from myosa.common import db
from myosa.mcp_servers.konum import server as srv
from tests.helpers import call, stdio_server

PID = "p-ayse"
LAT, LON = 41.0505, 28.9938
# 1 derece enlem ~111.2 km; 0.0030 derece ~ 334 m
KUZEY = 0.0030


def loc(ts, dlat=0.0, dlon=0.0):
    db.insert("locations", {"patient_id": PID, "ts": f"2026-12-05T{ts}", "lat": LAT + dlat, "lon": LON + dlon})


def test_evde():
    loc("16:40:00", 0.0005)
    r = srv.get_current_location()
    assert r["ok"] and r["guvenli_bolgede"] and r["evden_uzaklik_m"] < 100
    assert srv.check_safe_zone()["guvenli_bolgede"] is True


def test_disarida_ve_rota():
    loc("15:00:00")
    loc("16:00:00", KUZEY * 1.5)  # ~500 m kuzey
    loc("16:30:00", KUZEY * 1.5)
    loc("16:40:00", KUZEY * 1.5)
    c = srv.check_safe_zone()
    assert c["guvenli_bolgede"] is False and c["disarida_m"] > 100
    assert c["disarida_dakika"] == 45
    r = srv.get_route_home()
    assert r["yon"] == "güney"  # evi guneyde
    assert "Çınar Sokak'a" in r["metin"] and "metre" in r["metin"]
    assert r["aileyi_ara"] is False


def test_rota_yon_kuzeydogu_ve_uzak():
    loc("16:40:00", -KUZEY, -KUZEY * 1.3)  # ev kuzeydoguda
    r = srv.get_route_home()
    assert r["yon"] == "kuzeydoğu"
    loc("16:44:00", 0.02)  # ~2.2 km
    r = srv.get_route_home()
    assert r["aileyi_ara"] is True and "Ailenden" in r["metin"]


def test_olaylar():
    loc("09:00:00")
    loc("10:00:00", KUZEY * 2)
    loc("11:00:00", KUZEY * 2)
    loc("12:00:00", 0.0002)
    loc("14:00:00", KUZEY * 3)
    loc("16:40:00", KUZEY * 3)
    loc("18:00:00", 0.0)  # gelecek: now'dan sonra, sayilmaz
    e = srv.get_location_events()
    assert [x["tur"] for x in e["olaylar"]] == ["cikis", "donus", "cikis"]
    assert e["su_an_disarida"] is True


def test_veri_yok():
    assert srv.get_current_location()["error"] == "insufficient_data"


def test_stdio():
    loc("16:40:00", KUZEY * 1.5)

    async def go():
        async with stdio_server("konum", role="gozetim") as s:
            r = await call(s, "check_safe_zone", {})
            assert r["ok"] and r["guvenli_bolgede"] is False
            r = await call(s, "get_route_home", {})
            assert r["error"] == "forbidden"  # gozetim rolunde yok
    asyncio.run(go())
