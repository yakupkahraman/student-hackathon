"""Ajan katmani testleri. Gercek LLM yerine sahte LLM (fake_llm) kullanilir; e2e testler sunucu modulleri
yoksa skip edilir."""
import json
import time
from types import SimpleNamespace

import pytest

from myosa.ajanlar import fake_llm, mcp_pool, orchestrator, prompts, router
from myosa.common import config, db, permissions

PID = "p-ayse"


def _need(*servers):
    missing = [s for s in servers if not mcp_pool.server_exists(s)]
    if missing:
        pytest.skip(f"sunucu modulu yok: {missing}")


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


# ---------------------------------------------------------------- sahte LLM birim
def _msgs(role, text, extra=()):
    return [{"role": "system", "content": f"[AJAN:{role}] x"}, {"role": "user", "content": text}, *extra]


def test_fake_tool_selection_respects_available_tools():
    d = fake_llm.decide(_msgs("hasta", "İlacımı içtim mi?"), {"get_medication_status", "find_person"})
    assert [c["name"] for c in d["tool_calls"]] == ["get_medication_status"]
    d = fake_llm.decide(_msgs("hasta", "İlacımı içtim mi?"), {"find_person"})        # arac yok -> arac cagrisi yok
    assert "tool_calls" not in d
    d = fake_llm.decide(_msgs("hasta", "Elif kim?"), {"find_person"})
    assert d["tool_calls"][0]["args"] == {"name": "Elif"}


def test_fake_final_answer_from_tool_result():
    tc = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "get_medication_status", "arguments": "{}"}}]}
    res = {"role": "tool", "tool_call_id": "c1", "content": json.dumps(
        {"ok": True, "doses": [{"name": "Donepezil", "time": "09:00", "taken": True, "taken_at": "2026-12-05T09:05:00"}]})}
    d = fake_llm.decide(_msgs("hasta", "İlacımı içtim mi?", [tc, res]), {"get_medication_status"})
    assert "09:00" in d["content"] and d["content"].startswith("Evet")


def test_fake_router_returns_json():
    msgs = _msgs("router", json.dumps({"kaynak": "caregiver", "metin": "nasılım"}))
    d = fake_llm.decide(msgs, set())
    assert router.parse_decision(d["content"]).ajan == "bakim_veren"


def test_fake_cikarim_statement_proposes_memory():
    d = fake_llm.decide(_msgs("cikarim", "Dün torunum Elif bana geldi ve çay içtik"), {"propose_memory", "log_recall"})
    assert d["tool_calls"][0]["name"] == "propose_memory"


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


async def test_pool_real_server_hides_forbidden_tools():
    _need("bildirim")
    srv = mcp_pool.servers_for_role("hasta", PID, "c1")
    bil = [s for s in srv if s.name == "bildirim"][0]
    async with bil:
        from agents import RunContextWrapper, Agent
        names = {t.name for t in await bil.list_tools(RunContextWrapper(None), Agent(name="x"))}
    assert "speak_to_patient" in names
    assert "notify_family" not in names and "schedule_reminder" not in names


# ---------------------------------------------------------------- e2e (sahte LLM + gercek MCP)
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


def seed_ayse(hr_rising=True):
    mid = db.insert("medications", {"patient_id": PID, "name": "Donepezil", "dose": "5 mg",
                                    "times": json.dumps(["09:00", "21:00"]), "window_minutes": 120, "active": 1})
    db.insert("medication_logs", {"patient_id": PID, "medication_id": mid, "scheduled_time": "09:00",
                                  "date": "2026-12-05", "taken_at": "2026-12-05T09:05:00", "source": "patient"})
    db.insert("persons", {"patient_id": PID, "name": "Elif", "relation": "torun", "status": "approved",
                          "description": "Torunu", "created_at": "2026-11-10T10:00:00"})
    db.insert("routines", {"patient_id": PID, "title": "Akşam çayı", "time": "17:00", "kind": "meal"})
    for d in range(1, 6):          # sabah dinlenme nabzi ~70
        db.insert("vitals", {"patient_id": PID, "ts": f"2026-12-0{d}T09:00:00", "heart_rate": 70, "steps": 100})
    if hr_rising:
        for ts in ("16:00", "16:15", "16:30", "16:38", "16:41", "16:44"):
            db.insert("vitals", {"patient_id": PID, "ts": f"2026-12-05T{ts}:00", "heart_rate": 108, "steps": 40})


async def test_e2e_patient_medication(fake_server):
    _need("bakim", "hafiza", "bildirim")
    seed_ayse()
    r = await orchestrator.handle_patient_message(PID, "İlacımı içtim mi?")
    assert "get_medication_status" in r["tool_calls"]
    assert "09:00" in r["cevap"]
    assert r["router"]["ajan"] == "hasta"
    msgs = db.query("SELECT speaker FROM messages WHERE patient_id=?", (PID,))
    assert [m["speaker"] for m in msgs] == ["patient", "assistant"]


async def test_e2e_patient_find_person(fake_server):
    _need("bakim", "hafiza", "bildirim")
    seed_ayse()
    r = await orchestrator.handle_patient_message(PID, "Elif kim?")
    assert "find_person" in r["tool_calls"] and "torun" in r["cevap"]


async def test_e2e_caregiver_uses_analysis_tools(fake_server):
    _need("analiz", "kocluk")
    seed_ayse()
    r = await orchestrator.handle_caregiver_message(PID, "Annem akşamları neden huzursuz, ne yapabilirim?")
    names = set(r["tool_calls"])
    assert names & {"get_hourly_pattern", "detect_changes"}
    assert names & {"get_strategy_scores", "search_guidance"}
    assert "doktor" in r["cevap"].lower()


async def test_e2e_surveillance_rising_hr(fake_server):
    _need("analiz", "giyilebilir", "bildirim", "konum", "kocluk", "bakim")
    seed_ayse()
    r = await orchestrator.run_surveillance(PID)
    assert "get_current_risk" in r["tool_calls"]
    assert "speak_to_patient" in r["tool_calls"] and "notify_family" in r["tool_calls"], r
    auds = {(n["audience"], n["level"]) for n in r["bildirimler"]}
    assert ("patient", "info") in auds or any(a == "patient" for a, _ in auds)
    assert ("family", "info") in auds


async def test_e2e_sensor_event_triggers_agent(fake_server):
    _need("analiz", "giyilebilir", "bildirim", "konum", "kocluk", "bakim")
    seed_ayse(hr_rising=False)
    for ts in ("16:38", "16:41", "16:44"):
        db.insert("vitals", {"patient_id": PID, "ts": f"2026-12-05T{ts}:00", "heart_rate": 105, "steps": 30})
    r = await orchestrator.handle_sensor_event(PID, {"heart_rate": 106, "ts": "2026-12-05T16:45:00"})
    assert "vitals" in r["saklanan"] and r["kural"]["needs_agent"] and r["ajan_calisti"]


async def test_e2e_evening_report(fake_server):
    _need("rapor", "analiz", "hafiza", "bakim", "giyilebilir", "konum")
    seed_ayse()
    r = await orchestrator.run_evening_report(PID)
    assert r["ok"] and "create_daily_family_report" in r["tool_calls"]


async def test_service_endpoints(fake_server):
    _need("bakim", "hafiza", "bildirim")
    import httpx
    from myosa.service.app import app
    seed_ayse()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/health")).json()["ok"]
        r = await c.post("/chat/patient", json={"patient_id": PID, "text": "İlacımı içtim mi?"})
        assert r.status_code == 200 and "09:00" in r.json()["cevap"]
        assert (await c.post("/chat/patient", json={"patient_id": "yok", "text": "x"})).status_code == 404
        r = await c.get("/notifications", params={"patient_id": PID})
        assert r.status_code == 200 and "bildirimler" in r.json()
        r = await c.get("/review-queue", params={"patient_id": PID})
        assert r.status_code == 200
