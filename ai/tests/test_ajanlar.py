"""Ajan katmani testleri. Gercek LLM yerine sahte LLM (fake_llm) kullanilir (in-process, gercek HTTP).
Arac sunuculari surec icinde (``ici`` modu) calisir; sunucu modulu import edilemiyorsa o testler skip edilir.
Veri: tests.conftest'teki demo hasta (Ayse Yilmaz, ortak_demo)."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from myosa.ajanlar import fake_llm, kurallar, mcp_pool, orchestrator, prompts, router
from myosa.common import config, db, permissions, session
from tests.conftest import PATIENT_ID as PID


def _need(*servers):
    missing = [s for s in servers if not mcp_pool.server_available(s)]
    if missing:
        pytest.skip(f"sunucu modulu yok/bozuk: {missing}")


# ---------------------------------------------------------------- router
def test_router_parse_ok():
    d = router.parse_decision('Tamam: {"ajan":"hasta","niyet":"ilac","aciliyet":"dusuk","gerekce":"x"}')
    assert d.ajan == "hasta" and d.kaynak == "model"


@pytest.mark.parametrize("bad", ["merhaba", "{bozuk", '{"ajan":"yok","niyet":"a","aciliyet":"dusuk","gerekce":"b"}',
                                 '{"ajan":"hasta"}'])
def test_router_parse_bad(bad):
    with pytest.raises(ValueError):
        router.parse_decision(bad)


async def test_router_fallback_on_garbage(monkeypatch):
    async def garbage(payload):
        return "bu json degil"
    monkeypatch.setattr(router, "_ask_model", garbage)
    d = await router.route("patient", "Kayboldum, eve nasıl giderim?")
    assert d.kaynak == "kural_yedek" and d.ajan == "hasta" and d.aciliyet == "yuksek"
    d = await router.route("caregiver", "Akşamları neden huzursuz?")
    assert d.ajan == "bakim_veren"
    d = await router.route("sensor", "", {"type": "heart_rate"})
    assert d.ajan == "gozetim"
    d = await router.route("scheduler", "rapor")
    assert d.ajan == "rapor"


# ---------------------------------------------------------------- istemler
@pytest.mark.parametrize("role", ["hasta", "gozetim", "cikarim", "bakim_veren", "rapor", "router"])
def test_prompts_have_marker(role):
    p = prompts.for_role(role, "A.T.")
    assert p.startswith(f"[AJAN:{role}]")


def test_prompt_content():
    assert "Emin değilim" in prompts.for_role("hasta", "A.T.")
    assert "DICE" in prompts.for_role("bakim_veren", "A.T.") and "doktor" in prompts.for_role("bakim_veren", "A.T.")
    assert "A.T." in prompts.for_role("hasta", "A.T.")


def test_prompt_profil_ve_kurallar():
    with session.oturum(PID, "hasta"):
        istem = orchestrator._istem("hasta")
    assert "Ayşe" in istem and "Ahmet (oğlu" in istem and "Mehmet (eşi)" in istem
    assert "Zeki Müren" in istem and "kalabalık ve gürültü" in istem
    assert "sorulursa" in istem and "ASLA" in istem           # vefat edenler, ilac adi/doz yasagi
    assert "Donepezil" not in istem
    with session.oturum(PID, "gozetim"):
        assert "Tetikleyiciler" in orchestrator._istem("gozetim")


# ---------------------------------------------------------------- sahte LLM birim
def _msgs(role, text, extra=()):
    return [{"role": "system", "content": f"[AJAN:{role}] x"}, {"role": "user", "content": text}, *extra]


def _sonuc(name, payload, cid="c1"):
    tc = {"role": "assistant", "content": None, "tool_calls": [
        {"id": cid, "type": "function", "function": {"name": name, "arguments": "{}"}}]}
    return [tc, {"role": "tool", "tool_call_id": cid, "content": json.dumps(payload, ensure_ascii=False)}]


def test_fake_tool_selection_respects_available_tools():
    d = fake_llm.decide(_msgs("hasta", "İlacımı içtim mi?"), {"get_medication_status", "find_person"})
    assert [c["name"] for c in d["tool_calls"]] == ["get_medication_status"]
    d = fake_llm.decide(_msgs("hasta", "İlacımı içtim mi?"), {"find_person"})        # arac yok -> arac cagrisi yok
    assert "tool_calls" not in d
    d = fake_llm.decide(_msgs("hasta", "Ahmet kim?"), {"find_person"})
    assert d["tool_calls"][0]["args"] == {"name": "Ahmet"}
    d = fake_llm.decide(_msgs("hasta", "Mehmet nerede?"), {"find_person", "get_route_home"})
    assert d["tool_calls"][0] == {"name": "find_person", "args": {"name": "Mehmet"}}
    d = fake_llm.decide(_msgs("hasta", "Ne yapıyordum?"), {"get_current_activity"})
    assert d["tool_calls"][0]["name"] == "get_current_activity"
    d = fake_llm.decide(_msgs("hasta", "İçtim"), {"log_medication_taken", "get_medication_status"})
    assert d["tool_calls"][0]["name"] == "log_medication_taken"


def test_fake_ilac_cevabi_etiketle_ve_ilac_adi_yok():
    res = _sonuc("get_medication_status", {"ok": True, "doses": [
        {"etiket": "sabah ilacı", "saat": "09:00", "taken": True, "zaman": "2026-12-05T09:05:00"},
        {"etiket": "akşam ilacı", "saat": "21:00", "taken": False}]})
    d = fake_llm.decide(_msgs("hasta", "İlacımı içtim mi?", res), {"get_medication_status"})
    assert d["content"].startswith("Sabah ilacını içtin") and "09:05" in d["content"] and "Akşam ilacın" in d["content"]


def test_fake_vefat_ve_kisi():
    vefat = _sonuc("find_person", {"ok": True, "kisi": {"ad": "Mehmet", "iliski": "eşi", "vefat": True,
                                                       "sorulursa": "Mehmet Bey'i çok sevdiğini biliyoruz."}})
    d = fake_llm.decide(_msgs("hasta", "Mehmet nerede?", vefat), {"find_person"})
    assert d["content"] == "Mehmet Bey'i çok sevdiğini biliyoruz."
    kisi = _sonuc("find_person", {"ok": True, "kisi": {"ad": "Ahmet", "iliski": "oğlu", "vefat": False}})
    d = fake_llm.decide(_msgs("hasta", "Ahmet kim?", kisi), {"find_person"})
    assert d["content"].startswith("Ahmet, senin oğlun")


def test_fake_ilac_kaydi_cift_doz():
    ok_ = _sonuc("log_medication_taken", {"ok": True, "durum": "kaydedildi"})
    assert "not aldım" in fake_llm.decide(_msgs("hasta", "İçtim", ok_), {"log_medication_taken"})["content"]
    cift = _sonuc("log_medication_taken", {"ok": False, "error": "already_taken", "message": "x"})
    assert "zaten" in fake_llm.decide(_msgs("hasta", "İçtim", cift), {"log_medication_taken"})["content"]


def test_fake_router_returns_json():
    msgs = _msgs("router", json.dumps({"kaynak": "caregiver", "metin": "nasılım"}))
    d = fake_llm.decide(msgs, set())
    assert router.parse_decision(d["content"]).ajan == "bakim_veren"


def test_fake_cikarim_eylem_json_ve_oneri():
    d = fake_llm.decide(_msgs("cikarim", "Çaydanlığı ocağa koydum"), set())
    assert json.loads(d["content"]) == {"eylem": "çaydanlığı ocağa koydu"}
    d = fake_llm.decide(_msgs("cikarim", "Dün torunum Deniz bana geldi ve çay içtik"), {"propose_memory", "log_recall"})
    assert d["tool_calls"][0]["name"] == "propose_memory"


def test_fake_gozetim_sema_ile_arguman():
    schemas = {"speak_to_patient": {"parameters": {"properties": {"metin": {}, "calm_mode": {}}}},
               "notify_family": {"description": "sarı/turuncu bildirim", "parameters": {"properties": {
                   "baslik": {}, "metin": {}, "seviye": {}}}}}
    veri = {"get_current_risk": [{"ok": True, "risk": 0.8}]}
    calls = fake_llm.plan_gozetim_actions(veri, set(schemas), schemas)
    assert calls[0]["args"]["metin"] and calls[0]["args"]["calm_mode"] is True
    assert calls[1]["args"]["seviye"] == "sari" and calls[1]["args"]["baslik"]


# ---------------------------------------------------------------- deterministik kurallar
def test_kurallar_acil_ara_yer_eylem():
    assert kurallar.acil_mi("Düştüm!") and kurallar.acil_mi("kayboldum, yardım et") and not kurallar.acil_mi("Merhaba")
    r = [{"ad": "Ahmet Yılmaz", "telefon": "1"}, {"ad": "Zeynep Yılmaz", "telefon": "2"}]
    aile = [{"ad": "Ahmet", "yakinlik": "oğlu"}, {"ad": "Zeynep", "yakinlik": "kızı"}]
    assert kurallar.ara_kisisi("Zeynep'i ara", r, aile)["telefon"] == "2"
    assert kurallar.ara_kisisi("kızımla konuşmak istiyorum", r, aile)["telefon"] == "2"
    assert kurallar.ara_kisisi("birini ara", r, aile)["telefon"] == "1"            # eslesme yok -> ilk refakatci
    assert kurallar.ara_niyeti("Ahmet'i ara") and not kurallar.ara_niyeti("Ahmet beni aradı mı?")
    bolgeler = ["Ev", "Beşiktaş Çarşı", "Yıldız Parkı"]
    assert kurallar.yer_beyani("Beşiktaş çarşısındayım", bolgeler) == "Beşiktaş Çarşı"
    assert kurallar.yer_beyani("parktayım", bolgeler) == "Yıldız Parkı"
    assert kurallar.yer_beyani("çarşıya gidiyorum", bolgeler) is None
    assert kurallar.eylem_ozeti("Çaydanlığı ocağa koydum") == "çaydanlığı ocağa koydu"
    assert kurallar.eylem_ozeti("İlacımı içtim") is None and kurallar.eylem_ozeti("Ne yapıyordum?") is None
    assert kurallar.tekrar_eden_soru("İlacımı içtim mi?", ["Merhaba", "İlacımı içtim mi?"])
    assert not kurallar.tekrar_eden_soru("İlacımı içtim mi?", ["Havalar soğudu"])


def test_tani_dili_temizle():
    assert orchestrator.tani_dili_temizle("Bugün iyi görünüyor. Bir teşhis koyamam. Yarın konuşuruz.") == \
        "Bugün iyi görünüyor. Yarın konuşuruz."


# ---------------------------------------------------------------- mcp_pool
def test_pool_filters_forbidden_tools():
    ctx = SimpleNamespace(server_name="bildirim")
    f = mcp_pool.make_tool_filter("hasta")
    assert f(ctx, SimpleNamespace(name="speak_to_patient"))
    assert not f(ctx, SimpleNamespace(name="notify_family"))
    f = mcp_pool.make_tool_filter("gozetim")
    assert f(ctx, SimpleNamespace(name="notify_family"))


def test_pool_skips_missing_servers_and_lists_role_servers(monkeypatch):
    monkeypatch.setattr(mcp_pool, "server_exists", lambda n: n == "hafiza")
    servers = mcp_pool.servers_for_role("hasta", PID, "c1")
    assert [s.name for s in servers] == ["hafiza"]


def test_pool_ici_modu_izinli_araclari_function_tool_yapar():
    _need("bildirim", "hafiza", "bakim")
    assert config.arac_modu() == "ici"
    hasta = {t.name for t in mcp_pool.function_tools_for_role("hasta")}
    assert {"find_person", "get_medication_status", "log_medication_taken", "speak_to_patient"} <= hasta
    assert "notify_family" not in hasta and "propose_memory" not in hasta        # izin tablosu uygulanir
    assert "notify_family" in {t.name for t in mcp_pool.function_tools_for_role("gozetim")}


async def test_pool_ici_modu_baglam_arac_threadine_tasinir(monkeypatch):
    seen = {}

    def kimlik() -> dict:
        """Oturum kimligini doner."""
        s = session.current()
        seen.update(pid=s.patient_id, rol=s.agent_role, jwt=session.user_jwt(), now=session.now_iso())
        return {"ok": True}

    monkeypatch.setitem(permissions.ROLE_TOOLS, "testrol", {"hafiza.kimlik"})
    monkeypatch.setitem(mcp_pool._moduller, "hafiza", SimpleNamespace(srv=SimpleNamespace(araclar={"kimlik": kimlik})))
    tool = mcp_pool.function_tools_for_role("testrol")[0]
    assert tool.name == "kimlik"
    from agents.tool_context import ToolContext
    with session.oturum(PID, "testrol", "c9", now="2026-12-05T10:45:00+03:00", user_jwt="jwt-x"):
        ctx = ToolContext(context=None, tool_name="kimlik", tool_call_id="t1", tool_arguments="{}")
        out = await tool.on_invoke_tool(ctx, "{}")
    assert json.loads(out) == {"ok": True}
    assert seen == {"pid": PID, "rol": "testrol", "jwt": "jwt-x", "now": "2026-12-05T10:45:00"}


async def test_call_tool_ici_modu():
    _need("bildirim")
    r = await mcp_pool.call_tool("sistem", PID, "bildirim", "list_notifications")
    assert r["ok"] is True
    r = await mcp_pool.call_tool("hasta", PID, "bildirim", "notify_family", {"message": "x"})
    assert r["error"] == "forbidden"


async def test_call_tool_surec_modu(monkeypatch):
    _need("bildirim")
    monkeypatch.setenv("MYOSA_ARAC_MODU", "surec")
    r = await mcp_pool.call_tool("sistem", PID, "bildirim", "list_notifications")
    assert r["ok"] is True


async def test_pool_real_server_hides_forbidden_tools(monkeypatch):
    _need("bildirim")
    monkeypatch.setenv("MYOSA_ARAC_MODU", "surec")
    srv = mcp_pool.servers_for_role("hasta", PID, "c1")
    bil = [s for s in srv if s.name == "bildirim"][0]
    async with bil:
        from agents import Agent, RunContextWrapper
        names = {t.name for t in await bil.list_tools(RunContextWrapper(None), Agent(name="x"))}
    assert "speak_to_patient" in names
    assert "notify_family" not in names and "schedule_reminder" not in names


# ---------------------------------------------------------------- e2e (sahte LLM + surec ici araclar)
@pytest.fixture
def fake_server(monkeypatch):
    port = fake_llm.free_port()
    server, th = fake_llm.run_fake_llm(port, background=True)
    url = f"http://127.0.0.1:{port}/v1"
    monkeypatch.setenv("LLM_BASE_URL", url)
    monkeypatch.setattr(config, "LLM_BASE_URL", url)
    monkeypatch.setattr(config, "LLM_API_KEY", "yok")
    yield url
    server.should_exit = True
    th.join(timeout=5)


async def _hasta(metin, konusma_id=None, zaman=None):
    return await orchestrator.sohbet_ayrintili("hasta", PID, metin, konusma_id, zaman)


async def test_e2e_ilac_sorusu_etiketle(fake_server):
    _need("bakim", "hafiza", "bildirim")
    cevap, ic = await _hasta("İlacımı içtim mi?")
    assert "get_medication_status" in ic["tool_calls"]
    assert "sabah ilacın" in cevap["konusma_metni"].lower() and "Donepezil" not in cevap["konusma_metni"]
    msgs = db.query("SELECT speaker FROM messages WHERE patient_id=? ORDER BY ts, id", (PID,))
    assert [m["speaker"] for m in msgs] == ["patient", "assistant"]


async def test_e2e_ictim_ilac_kaydi_ve_cift_doz(fake_server):
    _need("bakim", "hafiza", "bildirim")
    sabah = "2026-12-05T09:30:00+03:00"
    cevap, ic = await _hasta("İçtim", zaman=sabah)
    assert "log_medication_taken" in ic["tool_calls"] and "not aldım" in cevap["konusma_metni"]
    assert db.query("SELECT id FROM ilac_kayitlari WHERE hasta_id=?", (PID,))
    cevap2, _ = await _hasta("İçtim", zaman=sabah)
    assert "zaten" in cevap2["konusma_metni"]
    assert len(db.query("SELECT id FROM ilac_kayitlari WHERE hasta_id=?", (PID,))) == 1


async def test_e2e_kisi_ve_vefat(fake_server):
    _need("bakim", "hafiza", "bildirim")
    cevap, ic = await _hasta("Ahmet kim?")
    assert "find_person" in ic["tool_calls"] and "oğlun" in cevap["konusma_metni"]
    cevap, ic = await _hasta("Mehmet nerede?")
    m = cevap["konusma_metni"]
    assert "find_person" in ic["tool_calls"]
    assert "Mehmet Bey'i çok sevdiğini biliyoruz" in m and "yaşıyor" not in m.lower()


async def test_e2e_ne_yapiyordum(fake_server):
    _need("bakim", "hafiza", "bildirim")
    cevap, ic = await _hasta("Ne yapıyordum?")
    assert "get_current_activity" in ic["tool_calls"]
    assert cevap["konusma_metni"]


async def test_e2e_konusma_gecmisi_sirali(fake_server):
    cevap, _ = await _hasta("Merhaba")
    await _hasta("Nasılsın", cevap["konusma_id"])
    with session.oturum(PID, "hasta", now=session.now()):
        gecmis = orchestrator.history(PID, cevap["konusma_id"], limit=10)
    assert [g["role"] for g in gecmis] == ["user", "assistant", "user", "assistant"]
    assert gecmis[0]["content"] == "Merhaba"


async def test_e2e_refakatci_kayit_yazmaz(fake_server):
    _need("analiz", "kocluk")
    cevap, ic = await orchestrator.sohbet_ayrintili("refakatci", PID, "Annem akşamları neden huzursuz?")
    assert cevap["kaynaklar"] == [] and cevap["eylemler"] == [] and cevap["konusma_metni"]
    assert db.query("SELECT id FROM kayitlar WHERE hasta_id=?", (PID,)) == []
    assert set(ic["tool_calls"]) & {"get_hourly_pattern", "detect_changes", "get_risk_window"}


async def test_e2e_gozetim_cikti_ve_bildirim(fake_server, monkeypatch):
    _need("analiz", "giyilebilir", "bildirim", "konum", "kocluk", "bakim")
    for ts in ("16:00", "16:15", "16:30", "16:38", "16:41", "16:44"):
        db.insert("vitals", {"patient_id": PID, "ts": f"2026-12-05T{ts}:00", "heart_rate": 108, "steps": 40})
    for d in range(1, 6):
        db.insert("vitals", {"patient_id": PID, "ts": f"2026-12-0{d}T09:00:00", "heart_rate": 70, "steps": 100})
    with session.oturum(PID, "sistem"):
        r = await orchestrator.run_surveillance(PID, kural_sonucu={})
    assert "get_current_risk" in r["tool_calls"]
    assert "notify_family" in r["tool_calls"] and "speak_to_patient" in r["tool_calls"]     # risk yuksek
    b = db.query("SELECT seviye, kaynak FROM bildirimler WHERE hasta_id=?", (PID,))
    assert b and all(x["seviye"] in ("sari", "turuncu") and x["kaynak"] == "ai" for x in b)     # kirmizi yok


async def test_e2e_aksam_raporu_ajan_yolu(fake_server):
    _need("rapor", "analiz", "hafiza", "bakim", "giyilebilir", "konum")
    with session.oturum(PID, "sistem"):
        r = await orchestrator.run_evening_report(PID)
    assert r["ok"] and "create_daily_family_report" in r["tool_calls"]
