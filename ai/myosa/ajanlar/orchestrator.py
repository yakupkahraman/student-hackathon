"""Ajan orkestrasyonu: router -> ilgili ajan (rolun MCP sunuculariyla) -> sonuc.
Hasta kimligi her zaman fonksiyon parametresinden (oturum) gelir; model asla patient_id gormez/vermez."""
import json
import logging
import uuid
from contextlib import AsyncExitStack
from typing import Any

from agents import Agent, Runner

from myosa.ajanlar import llm, mcp_pool, prompts, router
from myosa.ajanlar.util import parse_tool_output
from myosa.common import db, session

log = logging.getLogger("myosa.orkestra")
MAX_TURNS = 8


# ------------------------------------------------------------------ yardimcilar
def pseudonym(patient_id: str) -> str:
    p = db.one("SELECT pseudonym FROM patients WHERE id=?", (patient_id,))
    return p["pseudonym"] if p else "hasta"


def tool_calls_of(result) -> list[str]:
    names = []
    for it in result.new_items:
        if getattr(it, "type", "") == "tool_call_item":
            n = getattr(it.raw_item, "name", None)
            if n:
                names.append(n)
    return names


def tool_outputs_of(result) -> dict[str, list]:
    """arac adi -> cikti listesi (JSON'a cevrilmis)."""
    id2name, out = {}, {}
    for it in result.new_items:
        t = getattr(it, "type", "")
        if t == "tool_call_item":
            id2name[getattr(it.raw_item, "call_id", None)] = getattr(it.raw_item, "name", "?")
        elif t == "tool_call_output_item":
            cid = it.raw_item.get("call_id") if isinstance(it.raw_item, dict) else getattr(it.raw_item, "call_id", None)
            out.setdefault(id2name.get(cid, "?"), []).append(parse_tool_output(it.output))
    return out


def store_message(patient_id: str, conversation_id: str, speaker: str, text: str) -> None:
    db.insert("messages", {"patient_id": patient_id, "conversation_id": conversation_id,
                           "ts": session.now_iso(), "speaker": speaker, "text": text})


def history(patient_id: str, conversation_id: str, limit: int = 6) -> list[dict]:
    rows = db.query("SELECT speaker, text FROM messages WHERE patient_id=? AND conversation_id=? "
                    "ORDER BY rowid DESC LIMIT ?", (patient_id, conversation_id, limit))
    out = []
    for r in reversed(rows):
        out.append({"role": "assistant" if r["speaker"] == "assistant" else "user", "content": r["text"]})
    return out


async def run_agent(role: str, patient_id: str, user_input: Any, conversation_id: str | None = None) -> Any:
    """Rolun MCP sunucularini acar, ajani calistirir, sunuculari kapatir. RunResult doner."""
    async with AsyncExitStack() as stack:
        servers = []
        for s in mcp_pool.servers_for_role(role, patient_id, conversation_id):
            servers.append(await stack.enter_async_context(s))
        agent = Agent(name=role, instructions=prompts.for_role(role, pseudonym(patient_id)),
                      model=llm.get_model(), model_settings=llm.get_model_settings(), mcp_servers=servers)
        return await Runner.run(agent, user_input, max_turns=MAX_TURNS)


def _notif_ids(patient_id: str) -> set[str]:
    return {r["id"] for r in db.query("SELECT id FROM notifications WHERE patient_id=?", (patient_id,))}


def _new_notifs(patient_id: str, before: set[str]) -> list[dict]:
    return [r for r in db.query("SELECT * FROM notifications WHERE patient_id=? ORDER BY rowid", (patient_id,))
            if r["id"] not in before]


# ------------------------------------------------------------------ hasta
async def handle_patient_message(patient_id: str, text: str, conversation_id: str | None = None) -> dict:
    conversation_id = conversation_id or f"conv-{uuid.uuid4().hex[:8]}"
    decision = await router.route("patient", text)
    prior = history(patient_id, conversation_id)
    store_message(patient_id, conversation_id, "patient", text)
    result = await run_agent("hasta", patient_id, prior + [{"role": "user", "content": text}], conversation_id)
    cevap = str(result.final_output or "").strip() or "Seni dinliyorum."
    store_message(patient_id, conversation_id, "assistant", cevap)
    calls = tool_calls_of(result)
    cikarim_calls: list[str] = []
    try:
        cres = await run_agent("cikarim", patient_id, text, conversation_id)
        cikarim_calls = tool_calls_of(cres)
    except Exception as e:                        # cikarim hatasi cevabi bozmaz
        log.warning("cikarim ajani hata verdi: %s", e)
    return {"cevap": cevap, "ajan": "hasta", "conversation_id": conversation_id,
            "router": decision.model_dump(), "tool_calls": calls, "cikarim_tool_calls": cikarim_calls}


# ------------------------------------------------------------------ bakim veren
async def handle_caregiver_message(patient_id: str, text: str, conversation_id: str | None = None) -> dict:
    conversation_id = conversation_id or f"conv-{uuid.uuid4().hex[:8]}"
    decision = await router.route("caregiver", text)
    prior = history(patient_id, conversation_id)
    store_message(patient_id, conversation_id, "caregiver", text)
    result = await run_agent("bakim_veren", patient_id, prior + [{"role": "user", "content": text}], conversation_id)
    cevap = str(result.final_output or "").strip() or "Şu an yanıt üretemedim."
    store_message(patient_id, conversation_id, "assistant", cevap)
    return {"cevap": cevap, "ajan": "bakim_veren", "conversation_id": conversation_id,
            "router": decision.model_dump(), "tool_calls": tool_calls_of(result)}


# ------------------------------------------------------------------ gozetim
def _rules(patient_id: str) -> dict | None:
    try:
        from myosa.rules import engine
    except Exception as e:
        log.warning("kural motoru yok: %s", e)
        return None
    return engine.evaluate(patient_id)


async def run_surveillance(patient_id: str, kural_sonucu: dict | None = None) -> dict:
    before = _notif_ids(patient_id)
    kural = kural_sonucu if kural_sonucu is not None else _rules(patient_id)
    conv = f"gozetim-{uuid.uuid4().hex[:8]}"
    ozet, calls = "", []
    try:
        result = await run_agent("gozetim", patient_id, "Düzenli kontrol: durumu değerlendir.", conv)
        ozet, calls = str(result.final_output or "").strip(), tool_calls_of(result)
    except Exception as e:
        log.exception("gozetim ajani hata verdi")
        ozet = f"Gözetim ajanı çalışamadı: {e}"
    return {"ozet": ozet, "tool_calls": calls, "kural": kural,
            "bildirimler": _new_notifs(patient_id, before)}


# ------------------------------------------------------------------ sensor
def store_sensor_event(patient_id: str, event: dict) -> list[str]:
    ts = event.get("ts") or session.now_iso()
    stored = []
    if event.get("heart_rate") is not None or event.get("steps") is not None:
        db.insert("vitals", {"patient_id": patient_id, "ts": ts, "heart_rate": event.get("heart_rate"),
                             "steps": event.get("steps")})
        stored.append("vitals")
    if event.get("lat") is not None and event.get("lon") is not None:
        db.insert("locations", {"patient_id": patient_id, "ts": ts, "lat": event["lat"], "lon": event["lon"],
                                "label": event.get("label")})
        stored.append("locations")
    return stored


async def handle_sensor_event(patient_id: str, event: dict) -> dict:
    stored = store_sensor_event(patient_id, event)
    before = _notif_ids(patient_id)
    kural = _rules(patient_id)
    huzursuz = bool(event.get("restlessness") or str(event.get("type", "")) in ("restlessness", "agitation"))
    needs_agent = bool(kural and kural.get("needs_agent")) or huzursuz
    out: dict = {"saklanan": stored, "kural": kural, "ajan_calisti": False}
    if needs_agent:
        s = await run_surveillance(patient_id, kural_sonucu=kural)
        out.update(ajan_calisti=True, ozet=s["ozet"], tool_calls=s["tool_calls"])
    out["bildirimler"] = _new_notifs(patient_id, before)
    return out


# ------------------------------------------------------------------ aksam raporu
async def run_evening_report(patient_id: str) -> dict:
    if not mcp_pool.server_exists("rapor"):
        return {"ok": False, "error": "not_found", "message": "rapor sunucusu henüz yok"}
    conv = f"rapor-{uuid.uuid4().hex[:8]}"
    try:
        result = await run_agent("rapor", patient_id, "Bugünün aile raporunu hazırla.", conv)
    except Exception as e:
        return {"ok": False, "error": "invalid", "message": f"rapor ajanı çalışamadı: {e}"}
    outs = tool_outputs_of(result).get("create_daily_family_report", [])
    rapor = outs[0] if outs else None
    if rapor is None:
        row = db.one("SELECT content FROM reports WHERE patient_id=? AND kind='daily_family' ORDER BY rowid DESC LIMIT 1",
                     (patient_id,))
        rapor = json.loads(row["content"]) if row else None
    return {"ok": rapor is not None, "rapor": rapor, "ozet": str(result.final_output or "").strip(),
            "tool_calls": tool_calls_of(result)}
