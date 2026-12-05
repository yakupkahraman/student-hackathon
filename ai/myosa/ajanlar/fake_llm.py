"""Deterministik, kural tabanli sahte LLM (OpenAI Chat Completions uyumlu). API anahtari yokken demo/test icin.

Calistirma:  python -m myosa.ajanlar.fake_llm --port 8799
Sonra:       LLM_BASE_URL=http://127.0.0.1:8799/v1

Ajani sistem istemindeki '[AJAN:<rol>]' isaretinden tanir; sadece istekte tanimli araclari cagirir.
Arac sonucu geldikten sonra, sonuclardan kisa Turkce bir cevap uretir.
"""
import argparse
import json
import re
import socket
import threading
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

from myosa.ajanlar.router import fallback_decision
from myosa.ajanlar.util import find_dicts, find_key, hhmm, norm, parse_tool_output

app = FastAPI(title="Myosa sahte LLM")


# ---------------------------------------------------------------- yardimcilar
def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return ""


def _agent_role(messages: list[dict]) -> str:
    for m in messages:
        if m.get("role") in ("system", "developer"):
            mt = re.search(r"\[AJAN:(\w+)\]", _text(m.get("content")))
            if mt:
                return mt.group(1)
    return "hasta"


def _turn(messages: list[dict]):
    """Son kullanici mesaji ve ondan sonraki arac turlari (assistant tool_calls + sonuclar)."""
    last_user = max((i for i, m in enumerate(messages) if m.get("role") == "user"), default=-1)
    user_text = _text(messages[last_user].get("content")) if last_user >= 0 else ""
    after = messages[last_user + 1:]
    called: list[str] = []
    results: dict[str, list] = {}
    id2name: dict[str, str] = {}
    rounds = 0
    for m in after:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            rounds += 1
            for tc in m["tool_calls"]:
                id2name[tc["id"]] = tc["function"]["name"]
                called.append(tc["function"]["name"])
        elif m.get("role") == "tool":
            name = id2name.get(m.get("tool_call_id"), "?")
            results.setdefault(name, []).append(parse_tool_output(_text(m.get("content"))))
    return user_text, called, results, rounds


def _call(_n: str, **args) -> dict:
    return {"name": _n, "args": args}


def _extract_name(text: str) -> str | None:
    """'Elif kim?' -> Elif ; "Elif'in" -> Elif"""
    toks = re.findall(r"[\wÇĞİÖŞÜçğıöşü]+(?:'[\wçğıöşü]+)?", text)
    stop = {"bu", "kim", "bu kim", "peki", "ama", "şu", "o", "bu", "kimdi", "kimdir"}
    for i, t in enumerate(toks):
        base = t.split("'")[0]
        if norm(base) in {"kim", "kimdi", "kimdir"} or base.lower() in stop:
            continue
        if base[:1].isupper() and i == 0 or (base[:1].isupper() and i > 0):
            return base
    for i, t in enumerate(toks):                       # "kardesim kim" -> iliski sozcugu
        if norm(t) in {"torunum", "kizim", "oglum", "esim", "komsum", "kardesim", "annem", "babam", "damadim", "gelinim"}:
            return norm(t).rstrip("m")
    return None


# ---------------------------------------------------------------- arac secimi (tur 1)
def plan_patient(text: str, tools: set[str]) -> list[dict]:
    t = norm(text)
    calls: list[dict] = []
    if re.search(r"ilac|ictim|hap\b|doz", t):
        calls.append(_call("get_medication_status"))
    if re.search(r"\bkim\b", t):
        name = _extract_name(text)
        if name:
            calls.append(_call("find_person", name=name))
    if re.search(r"ne yapiyordum|ne yapacagim|siradaki|programim|bugun ne", t):
        calls.append(_call("get_current_activity"))
    if re.search(r"\beve\b|eve nasil|kayboldum|nerdeyim|neredeyim|yolumu", t):
        calls.append(_call("get_route_home"))
    if not calls and re.search(r"hatirl|ani\b|anlat|nerede", t):
        calls.append(_call("search_memories", query=text))
    return calls


def plan_cikarim(text: str, tools: set[str]) -> list[dict]:
    t = norm(text)
    calls: list[dict] = []
    if re.search(r"ictim mi|unuttum|hatirlamiyorum|hatirlayamiyorum", t):
        calls.append(_call("log_recall", topic=text[:80], outcome="forgot"))
    elif re.search(r"kayboldum|neredeyim|nerdeyim|kim bu|bu kim", t):
        calls.append(_call("log_recall", topic=text[:80], outcome="confused"))
    elif re.search(r"yine|tekrar|az once sordum", t):
        calls.append(_call("log_recall", topic=text[:80], outcome="repeated_question"))
    elif re.search(r"hatirliyorum|hatirladim", t):
        calls.append(_call("log_recall", topic=text[:80], outcome="remembered"))
    is_question = "?" in text or re.search(r"\bmi\b|\bmu\b|\bmi\?|\bkim\b|\bne\b", t)
    if not is_question and len(t.split()) >= 3 and re.search(
            r"geldi|gitti|vardi|oldu|yaptim|yedim|gordum|sever|severim|sevdi|konustum|ziyaret|evlen|dogdu|aldi|ictik|gezdik", t):
        kisi = _person_in(text)
        args = {"content": text, "kind": "event"}
        if kisi:
            args["person_name"] = kisi
        calls.append(_call("propose_memory", **args))
    return calls


_NOT_NAMES = {"bugun", "dun", "yarin", "ben", "bana", "beni", "sen", "o", "bu", "annem", "babam", "sabah", "aksam"}


def _person_in(text: str) -> str | None:
    """Cumledeki ilk ozel ismi (buyuk harfle baslayan, yaygin kelime olmayan) bulur."""
    for w in re.findall(r"[A-ZÇĞİÖŞÜ][a-zçğıöşü]+", text):
        if norm(w) not in _NOT_NAMES:
            return w
    return None


def _sahiplik(kelime: str) -> str:
    """Turkce 2. tekil iyelik: torun->torunun, kizi->kizin, doktor->doktorun."""
    if not kelime:
        return kelime
    if kelime[-1].lower() in "aeıioöuü":
        return kelime + "n"
    son = next((c for c in reversed(kelime.lower()) if c in "aeıioöuü"), "u")
    ek = {"a": "ın", "ı": "ın", "e": "in", "i": "in", "o": "un", "u": "un", "ö": "ün", "ü": "ün"}[son]
    return kelime + ek


def plan_bakim_veren(text: str, tools: set[str]) -> list[dict]:
    t = norm(text)
    calls = [_call("get_risk_window"), _call("get_hourly_pattern"), _call("get_strategy_scores"),
             _call("search_guidance", query=text)]
    if re.search(r"degisim|bugun|sapma|normal", t):
        calls.append(_call("detect_changes"))
    if re.search(r"uyku|uyuma|gece", t):
        calls.append(_call("get_sleep"))
    if re.search(r"ilac", t):
        calls.append(_call("get_medication_status"))
    if re.search(r"unut|soru|tekrar|hafiza", t):
        calls.append(_call("get_forgetting_log"))
    if re.search(r"nasil|ne yapmal|ne yapabilir|bekle", t):
        calls.append(_call("get_dice_template"))
    return calls


def plan_gozetim(text: str, tools: set[str]) -> list[dict]:
    return [_call(n) for n in ("get_current_risk", "get_risk_window", "detect_changes", "get_strategy_scores",
                               "get_heart_rate", "check_safe_zone")]


def plan_rapor(text: str, tools: set[str]) -> list[dict]:
    return [_call("create_daily_family_report")]


PLANNERS = {"hasta": plan_patient, "cikarim": plan_cikarim, "bakim_veren": plan_bakim_veren,
            "gozetim": plan_gozetim, "rapor": plan_rapor}


def plan_gozetim_actions(results: dict[str, list], tools: set[str]) -> list[dict]:
    """Tur 2: okunan veriye gore hastaya soyle / aileye bildir."""
    risk = None
    r = results.get("get_current_risk")
    if r:
        v = find_key(r[0], ("risk", "risk_skoru", "score", "skor", "seviye"))
        try:
            risk = float(v)
        except (TypeError, ValueError):
            risk = None
    degisim = bool(find_key(results.get("detect_changes", [{}])[0], ("degisiklikler", "changes", "sapmalar")))
    hr = results.get("get_heart_rate")
    nabiz_yuksek = bool(hr and (find_key(hr[0], ("yukselme", "rise", "elevated")) not in (None, False, 0)))
    yuksek = (risk is not None and risk >= 0.5) or degisim or nabiz_yuksek
    if not yuksek:
        return []
    best = None
    sr = results.get("get_strategy_scores")
    if sr:
        d = find_dicts(sr[0], ("yontem", "name", "strateji", "strategy_name"))
        if d:
            best = d[0].get("yontem") or d[0].get("name") or d[0].get("strategy_name")
    ipucu = f" {best} iyi gelebilir." if best else ""
    calls = [_call("speak_to_patient", message="Hava biraz serinledi. Gel birlikte bir çay içelim, sakince oturalım.",
                   calm_mode=True),
             _call("notify_family", level="info",
                   message="Akşam saatlerine yaklaşırken huzursuzluk işaretleri görüldü." + ipucu +
                           " Yanında olmak ve sakin bir ortam sağlamak iyi gelebilir.")]
    return calls


# ---------------------------------------------------------------- final cevap (tur sonu)
def _meds_answer(res) -> str:
    items = find_dicts(res, ("taken", "alindi", "taken_at", "durum", "status"))
    alinanlar, bekleyen = [], []
    for it in items:
        name = it.get("name") or it.get("medication") or it.get("ilac") or "ilacını"
        sched = hhmm(it.get("scheduled_time") or it.get("time") or it.get("saat") or it.get("dose_time"))
        taken = it.get("taken")
        if taken is None:
            taken = it.get("alindi")
        if taken is None:
            taken = bool(it.get("taken_at")) or str(it.get("durum") or it.get("status")).lower() in ("taken", "alindi", "alındı")
        at = sched or hhmm(it.get("taken_at"))
        (alinanlar if taken else bekleyen).append((name, at))
    if alinanlar and not bekleyen:
        zamanlar = ", ".join(a for _, a in alinanlar if a)
        return f"Evet, ilacını bugün {zamanlar} dozunda içtin." if zamanlar else "Evet, ilacını içtin."
    if alinanlar:
        z = ", ".join(a for _, a in alinanlar if a)
        b = ", ".join(a for _, a in bekleyen if a)
        return f"{z} dozunu içtin. {b} dozu henüz görünmüyor." if z else f"Bir kısmını içtin. {b} dozu bekliyor."
    if bekleyen:
        b = ", ".join(a for _, a in bekleyen if a)
        return f"Henüz içmedin. {b} dozu seni bekliyor." if b else "Henüz içmedin."
    return "Emin değilim. İstersen ailene sorabiliriz."


def final_answer(role: str, user_text: str, results: dict[str, list], called: list[str]) -> str:
    if role == "router":
        return ""
    if role == "cikarim":
        return "Kaydettim." if called else "Kaydedilecek bir şey yok."
    if role == "rapor":
        rp = results.get("create_daily_family_report")
        if rp and isinstance(rp[0], dict) and rp[0].get("ok") is False:
            return "Rapor oluşturulamadı."
        return "Bugünün aile raporu hazır."
    if role == "gozetim":
        if "speak_to_patient" in called or "notify_family" in called:
            return "Akşam huzursuzluğu riski yüksek görünüyor. Hastaya sakinleştirici bir cümle söyledim, aileye bilgi notu gönderdim."
        return "Şu an belirgin bir risk yok; ek bir işlem yapmadım."
    if role == "bakim_veren":
        parts = []
        rw = results.get("get_risk_window")
        if rw and isinstance(rw[0], dict) and rw[0].get("baslangic"):
            w = rw[0]
            kaynak = "kendi verisine göre" if w.get("kaynak") == "kisisel_veri" else "genel bilgilere göre"
            parts.append(f"{kaynak.capitalize()} zor saatleri {w['baslangic']}–{w['bitis']} arası.")
        sr = results.get("get_strategy_scores")
        if sr:
            d = [x for x in find_dicts(sr[0], ("yontem", "name", "strateji", "strategy_name")) if isinstance(x, dict)]
            if d:
                x = d[0]
                ad = x.get("yontem") or x.get("name") or x.get("strateji") or x.get("strategy_name")
                oran = x.get("basari_orani")
                ek = f" (denemelerin %{round(oran * 100)}'inde işe yaradı)" if isinstance(oran, (int, float)) else ""
                parts.append(f"Onda en çok işe yarayan yöntem: {ad}{ek}.")
        g = results.get("search_guidance")
        if g:
            d = find_dicts(g[0], ("baslik", "title"))
            if d:
                parts.append(f"Rehber önerisi ({d[0].get('baslik') or d[0].get('title')}): {d[0].get('icerik', '')}".strip())
        parts.append("DICE ile ilerleyelim: davranışı tanımlayın, tetikleyiciyi araştırın, bir yöntem seçin, sonra sonucu birlikte değerlendirelim.")
        parts.append("Belirgin bir değişiklik fark ederseniz doktorunuzla konuşmanızı öneririm.")
        return " ".join(parts)
    # hasta
    if "get_medication_status" in results:
        return _meds_answer(results["get_medication_status"][0])
    if "find_person" in results:
        r = results["find_person"][0]
        if isinstance(r, dict) and r.get("ok") is False:
            return "Emin değilim. Birlikte aileye bakalım mı?"
        d = find_dicts(r, ("relation", "iliski"))
        if d:
            p = d[0]
            ad = p.get("ad") or p.get("name") or "Bu kişi"
            return f"{ad}, senin {_sahiplik(p.get('iliski') or p.get('relation'))}. Seni çok seviyor."
        return "Emin değilim."
    if "get_current_activity" in results:
        r = results["get_current_activity"][0]
        simdi = find_key(r, ("current", "simdi", "su_an", "now"))
        sirada = find_key(r, ("next", "siradaki", "sonraki"))
        def _t(x):
            return (x.get("title") or x.get("baslik")) if isinstance(x, dict) else x
        parts = []
        if simdi:
            parts.append(f"Şu an {_t(simdi)} zamanı.")
        if sirada:
            parts.append(f"Sırada {_t(sirada)} var.")
        return " ".join(parts) or "Şu an özel bir şeyin yok. Dinlenebilirsin."
    if "get_route_home" in results:
        r = results["get_route_home"][0]
        adimlar = find_key(r, ("adimlar", "steps", "tarif"))
        if isinstance(adimlar, list):
            adimlar = " ".join(str(a.get("metin") if isinstance(a, dict) and "metin" in a else a) for a in adimlar[:3])
        return f"Sakin ol, yanındayım. {adimlar or 'Eve birlikte yürüyelim.'}"
    if "search_memories" in results:
        d = find_dicts(results["search_memories"][0], ("content",))
        if d:
            return f"Şunu hatırlıyorum: {d[0]['content']}"
        return "Emin değilim."
    return "Seni dinliyorum. Yanındayım."


# ---------------------------------------------------------------- karar
def decide(messages: list[dict], tool_names: set[str]) -> dict:
    role = _agent_role(messages)
    user_text, called, results, rounds = _turn(messages)
    if role == "router":
        try:
            payload = json.loads(user_text)
        except Exception:
            payload = {"kaynak": "patient", "metin": user_text}
        d = fallback_decision(payload.get("kaynak", "patient"), payload.get("metin", ""), payload.get("olay"))
        out = d.model_dump()
        out["kaynak"] = "model"
        return {"content": json.dumps(out, ensure_ascii=False)}

    calls: list[dict] = []
    if rounds == 0:
        calls = PLANNERS.get(role, plan_patient)(user_text, tool_names)
    elif rounds == 1 and role == "gozetim":
        calls = plan_gozetim_actions(results, tool_names)
    calls = [c for c in calls if c["name"] in tool_names]
    # ayni arac iki kez cagrilmasin
    seen, uniq = set(), []
    for c in calls:
        if c["name"] not in seen and c["name"] not in called:
            seen.add(c["name"])
            uniq.append(c)
    if uniq:
        return {"tool_calls": uniq}
    return {"content": final_answer(role, user_text, results, called)}


def _response(model: str, d: dict) -> dict:
    msg: dict = {"role": "assistant", "content": d.get("content")}
    finish = "stop"
    if d.get("tool_calls"):
        finish = "tool_calls"
        msg["content"] = None
        msg["tool_calls"] = [{"id": f"call_{uuid.uuid4().hex[:12]}", "type": "function",
                              "function": {"name": c["name"], "arguments": json.dumps(c["args"], ensure_ascii=False)}}
                             for c in d["tool_calls"]]
    return {"id": f"chatcmpl-{uuid.uuid4().hex[:12]}", "object": "chat.completion", "created": int(time.time()),
            "model": model, "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def _sse(resp: dict):
    ch = resp["choices"][0]
    delta = dict(ch["message"])
    if "tool_calls" in delta:
        delta["tool_calls"] = [{"index": i, **tc} for i, tc in enumerate(delta["tool_calls"])]
    base = {"id": resp["id"], "object": "chat.completion.chunk", "created": resp["created"], "model": resp["model"]}
    yield "data: " + json.dumps({**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}) + "\n\n"
    yield "data: " + json.dumps({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": ch["finish_reason"]}],
                                 "usage": resp["usage"]}) + "\n\n"
    yield "data: [DONE]\n\n"


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    tool_names = {t["function"]["name"] for t in body.get("tools") or [] if t.get("type") == "function"}
    resp = _response(body.get("model", "fake"), decide(body.get("messages", []), tool_names))
    if body.get("stream"):
        return StreamingResponse(_sse(resp), media_type="text/event-stream")
    return JSONResponse(resp)


@app.get("/health")
async def health():
    return {"ok": True, "fake_llm": True}


# ---------------------------------------------------------------- calistirma
def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_fake_llm(port: int = 8799, background: bool = False):
    """Sahte LLM'i baslatir. background=True ise arka plan thread'inde calistirip (server, thread) doner."""
    import uvicorn
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    if not background:
        server.run()
        return None
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    return server, th


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    run_fake_llm(ap.parse_args().port)
