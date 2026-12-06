"""Ajan orkestrasyonu: sohbet (hasta / refakatci), gozetim, aksam raporu.

Hasta kimligi her zaman OTURUMDAN gelir (``session.oturum``); model asla patient_id gormez/vermez.
Servis katmani kimligi dogrular (JWT -> kullanici -> hasta) ve ``sohbet`` fonksiyonuna hasta_id verir.

Sohbet sozlesmesi (docs/api.md): cevap ``{konusma_id, konusma_metni, ekran_metni, kaynaklar, eylemler}``.
"""
import asyncio
import json
import logging
import re
import time
import uuid
from datetime import datetime
from typing import Any

from agents import Agent, Runner

from myosa.ajanlar import kurallar, llm, mcp_pool, prompts
from myosa.ajanlar.util import norm, parse_tool_output
from myosa.common import db, kaynak, session

log = logging.getLogger("myosa.orkestra")
MAX_TURNS = 8
VARSAYILAN_HASTA = "Seni dinliyorum."
YEDEK_CEVAP = "Şu an sana tam cevap veremiyorum. İstersen yakınlarını arayabilirim."
YEDEK_REFAKATCI = "Şu an yanıt üretemedim."
_TANI_DILI = re.compile(r"\b(teshis|tarama|tedavi)\w*")
# Glimmer bazen araci gercekten cagirmak yerine cagri bicimini duz metin olarak yaziyor
# ("<x:invoke>", "function_calls", "parameter name="). Bu metin kullaniciya asla gitmemeli.
_ARAC_SIZINTISI = re.compile(r"</?\w*:?(invoke|function_calls?|parameter|tool_call)\b|parameter name=", re.I)


def arac_sizintisi_mi(metin: str) -> bool:
    return bool(_ARAC_SIZINTISI.search(metin or ""))


# ------------------------------------------------------------------ yardimcilar
def pseudonym(patient_id: str) -> str:
    """Takma ad (kaynak.takma_ad). Oturum yoksa gecici oturum acilir."""
    with session.oturum(patient_id, "sistem", now=session.now()):
        return kaynak.takma_ad() or "hasta"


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
    """Sohbet satiri. id zaman damgalidir: ayni saniyedeki satirlar da sirasini korur (rowid kullanilmaz)."""
    db.insert("messages", {"id": f"{time.time_ns():020d}-{uuid.uuid4().hex[:8]}", "patient_id": patient_id,
                           "conversation_id": conversation_id, "ts": session.now_iso(), "speaker": speaker, "text": text})


def history(patient_id: str, conversation_id: str, limit: int = 6) -> list[dict]:
    rows = db.query("SELECT speaker, text FROM messages WHERE patient_id=? AND conversation_id=? "
                    "ORDER BY ts DESC, id DESC LIMIT ?", (patient_id, conversation_id, limit))
    # Sizdirilmis arac metni baglama geri verilirse model ayni bicimi tekrarliyor.
    return [{"role": "assistant" if r["speaker"] == "assistant" else "user", "content": r["text"]}
            for r in reversed(rows) if not arac_sizintisi_mi(r["text"])]


def profil_bilgisi(h: dict | None = None) -> dict:
    """Istemler icin profil (oturum hastasi). ``h`` verilirse hasta satiri yeniden okunmaz."""
    h = h if h is not None else (kaynak.hasta() or {})
    p = h.get("profil") or {}
    return {"ad": ((h.get("gercek_ad") or "").split() or [""])[0], "aile": list(p.get("aile") or []),
            "vefat": list(p.get("vefat_eden_yakinlar") or []),
            "sakinlestirenler": list(p.get("sakinlestirenler") or []),
            "tetikleyiciler": list(p.get("tetikleyiciler") or []), "rutin": list(p.get("rutin") or [])}


def _istem(role: str) -> str:
    if role == "router":
        return prompts.router()
    # Hasta satiri tek sorguyla okunur; her alan icin ayri okumak Supabase'e 7 gidis-donus demekti.
    h = kaynak.hasta() or {}
    return prompts.for_role(role, h.get("takma_ad") or "hasta", prompts.profil_metni(profil_bilgisi(h)))


def tani_dili_temizle(metin: str) -> str:
    """Kullaniciya gorunen metinde teshis/tarama/tedavi gecen cumleleri atar (son guvenlik agi)."""
    if not _TANI_DILI.search(norm(metin)):
        return metin
    cumleler = re.split(r"(?<=[.!?])\s+", metin)
    kalan = [c for c in cumleler if not _TANI_DILI.search(norm(c))]
    return " ".join(kalan).strip()


async def run_agent(role: str, patient_id: str, user_input: Any, conversation_id: str | None = None) -> Any:
    """Rolun araclariyla ajani calistirir (``ici``: FunctionTool, ``surec``: stdio MCP). RunResult doner.

    Araclar oturumdan hasta/rol/saat/JWT'yi okur; bu yuzden ajan KENDI rolunun oturumunda calisir
    (saat ve kullanici JWT'si disaridan devralinir)."""
    with session.oturum(patient_id, role, conversation_id, now=session.now(), user_jwt=session.user_jwt()):
        istem = await asyncio.to_thread(_istem, role)
        async with mcp_pool.arac_ortami(role, patient_id, conversation_id) as (servers, tools):
            agent = Agent(name=role, instructions=istem, model=llm.get_model(),
                          model_settings=llm.get_model_settings(
                              llm.SOHBET_SICAKLIGI if role == "hasta" else 0.2),
                          mcp_servers=servers, tools=tools)
            return await Runner.run(agent, user_input, max_turns=MAX_TURNS)


async def run_sohbet_ajani(role: str, patient_id: str, user_input: Any, conversation_id: str | None) -> Any:
    """Sohbet ajani; cevap arac sizintisiysa bir kez daha dener. Yine sizarsa ValueError (yedek cevaba duser)."""
    for _ in range(2):
        res = await run_agent(role, patient_id, user_input, conversation_id)
        if not arac_sizintisi_mi(str(res.final_output or "")):
            return res
        log.warning("%s ajani arac cagrisini metin olarak yazdi; yeniden deneniyor", role)
    raise ValueError("arac cagrisi metin olarak sizdi")


def _kritik_hata(e: Exception) -> bool:
    """Veri katmani hatalari (Supabase) cevabi 502'ye cevirir; digerleri (LLM vb.) yedek cevapla yutulur."""
    from myosa.common.supabase import SupabaseHatasi
    return isinstance(e, (db.DbHatasi, SupabaseHatasi))


# ------------------------------------------------------------------ sohbet
def _cikarim_json(metin: str) -> dict:
    m = re.search(r"\{.*\}", metin or "", re.S)
    if not m:
        return {}
    try:
        d = json.loads(m.group(0))
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


async def _hasta_hazirla(patient_id: str, konusma_id: str, metin: str) -> dict:
    """Ajan calismadan once gereken veri. Sorgular birbirinden bagimsiz; Supabase'de her biri ayri
    bir HTTP cagrisi oldugu icin paralel calisir (to_thread oturum baglamini kopyalar)."""
    async def bos() -> list:
        return []

    gecmis, aile, refakatciler, bolgeler, onceki = await asyncio.gather(
        asyncio.to_thread(history, patient_id, konusma_id),
        asyncio.to_thread(kaynak.aile),
        asyncio.to_thread(kaynak.refakatciler) if kurallar.ara_niyeti(metin) else bos(),
        asyncio.to_thread(kaynak.guvenli_bolgeler),
        asyncio.to_thread(kaynak.bugunku_kayitlar),
    )
    return {"gecmis": gecmis, "aile": aile, "refakatciler": refakatciler,
            "bolgeler": [b["ad"] for b in bolgeler], "onceki": [k["transkript"] for k in onceki]}


# Cevabi bekletmeyen isler (cikarim ajani). Referans tutulmazsa gorev yarida toplanabilir.
_ARKA_PLAN: set[asyncio.Task] = set()


def _arka_planda(coro) -> None:
    gorev = asyncio.create_task(coro)
    _ARKA_PLAN.add(gorev)
    gorev.add_done_callback(_ARKA_PLAN.discard)


async def arka_plani_bekle() -> None:
    """Testler ve kapanis icin: bekleyen arka plan islerinin bitmesini bekler."""
    while _ARKA_PLAN:
        await asyncio.gather(*list(_ARKA_PLAN), return_exceptions=True)


async def _cikarimi_isle(cikarim: "asyncio.Task", kayit_id: str, yap: dict) -> None:
    """Cikarim ajani bitince eylem ozetini kayda ekler. Kural tabanli ozet varsa o kalir."""
    try:
        sonuc = await cikarim
    except Exception as e:
        log.warning("cikarim ajani hata verdi: %s", e)
        return
    e = _cikarim_json(str(sonuc.final_output or "")).get("eylem")
    eylem = e.strip() if isinstance(e, str) and 0 < len(e.strip()) <= 160 else None
    if not eylem or "eylem" in yap:
        return
    yeni = {**yap, "eylem": eylem}
    try:
        await asyncio.to_thread(db.execute, "UPDATE kayitlar SET yapilandirilmis=? WHERE id=?", (yeni, kayit_id))
    except Exception as e:
        log.warning("cikarim eylemi kayda yazilamadi: %s", e)


def _hasta_bitir(patient_id: str, konusma_id: str, metin: str, cevap: str, yapilandirilmis: dict) -> str:
    store_message(patient_id, konusma_id, "patient", metin)
    store_message(patient_id, konusma_id, "assistant", cevap)
    return kaynak.kayit_yaz(metin, yapilandirilmis)


async def _hasta_sohbeti(patient_id: str, metin: str, konusma_id: str) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    hazir = await _hasta_hazirla(patient_id, konusma_id, metin)
    t_hazir = time.perf_counter()
    eylemler: list[dict] = []
    calls: list[str] = []
    cikarim: asyncio.Task | None = None

    if kurallar.acil_mi(metin):
        # LLM'e gitmeden: acil zinciri baslar (basarisizsa hata yukari cikar -> 502; yalan soylemeyiz).
        await asyncio.to_thread(kaynak.acil_baslat, {"metin": metin, "kaynak": "sohbet"})
        cevap = kurallar.ACIL_CEVAP
        eylemler.append({"tip": "acil_basladi"})
    else:
        girdi = hazir["gecmis"] + [{"role": "user", "content": metin}]
        # Cikarim ajani hastanin cevabina katki vermez; paralel baslar ama cevap onu beklemez.
        cikarim = asyncio.create_task(run_agent("cikarim", patient_id, metin, konusma_id))
        try:
            ana = await run_sohbet_ajani("hasta", patient_id, girdi, konusma_id)
            cevap = str(ana.final_output or "").strip() or VARSAYILAN_HASTA
            calls = tool_calls_of(ana)
        except Exception as e:
            if _kritik_hata(e):
                cikarim.cancel()
                raise
            log.error("hasta ajani hata verdi: %s", e)
            cevap = YEDEK_CEVAP
        cevap = tani_dili_temizle(cevap) or VARSAYILAN_HASTA

        if kurallar.ara_niyeti(metin):
            kisi = kurallar.ara_kisisi(metin, hazir["refakatciler"], hazir["aile"])
            if kisi:
                e = kurallar.ara_eylemi(kisi)
                eylemler.append(e)
                if norm(e["kisi_adi"]) not in norm(cevap):
                    cevap = f"{kurallar.belirtme(e['kisi_adi'])} arıyorum."

    yap: dict[str, Any] = {
        "tekrar_eden_soru": kurallar.tekrar_eden_soru(metin, hazir["onceki"]),
        "cevap": cevap, "konusma_id": konusma_id,
    }
    yer = kurallar.yer_beyani(metin, hazir["bolgeler"])
    if yer:
        yap["yer_beyani"] = yer
    eylem = kurallar.eylem_ozeti(metin)
    if eylem:
        yap["eylem"] = eylem
    t_ajan = time.perf_counter()
    kayit_id = await asyncio.to_thread(_hasta_bitir, patient_id, konusma_id, metin, cevap, yap)
    # Yavaslik nerede: veri hazirligi mi, model mi, kayit mi (Render loglarinda gorunur).
    log.info("hasta sohbeti sureleri: hazirlik=%.1fs ajan=%.1fs kayit=%.1fs araclar=%s",
             t_hazir - t0, t_ajan - t_hazir, time.perf_counter() - t_ajan, calls)
    if cikarim is not None:
        _arka_planda(_cikarimi_isle(cikarim, kayit_id, yap))
    return ({"konusma_id": konusma_id, "konusma_metni": cevap, "ekran_metni": cevap,
             "kaynaklar": [kayit_id], "eylemler": eylemler},
            {"tool_calls": calls, "yapilandirilmis": yap})


async def _refakatci_sohbeti(patient_id: str, metin: str, konusma_id: str) -> tuple[dict, dict]:
    gecmis = await asyncio.to_thread(history, patient_id, konusma_id)
    calls: list[str] = []
    try:
        res = await run_sohbet_ajani("bakim_veren", patient_id, gecmis + [{"role": "user", "content": metin}],
                                      konusma_id)
        cevap = str(res.final_output or "").strip() or YEDEK_REFAKATCI
        calls = tool_calls_of(res)
    except Exception as e:
        if _kritik_hata(e):
            raise
        log.error("bakim_veren ajani hata verdi: %s", e)
        cevap = YEDEK_REFAKATCI
    cevap = tani_dili_temizle(cevap) or YEDEK_REFAKATCI

    def _yaz():
        store_message(patient_id, konusma_id, "caregiver", metin)
        store_message(patient_id, konusma_id, "assistant", cevap)
    await asyncio.to_thread(_yaz)                      # refakatci konusmalari kayitlar'a YAZILMAZ
    return ({"konusma_id": konusma_id, "konusma_metni": cevap, "ekran_metni": cevap, "kaynaklar": [], "eylemler": []},
            {"tool_calls": calls})


def _zaman(istemci_zamani: str | None) -> datetime | None:
    if not istemci_zamani:
        return None
    try:
        return datetime.fromisoformat(istemci_zamani.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


async def sohbet_ayrintili(rol: str, patient_id: str, metin: str, konusma_id: str | None = None,
                           istemci_zamani: str | None = None, user_jwt: str | None = None) -> tuple[dict, dict]:
    """(sozlesme cevabi, ic bilgi). ic bilgi: tool_calls, yapilandirilmis."""
    konusma_id = konusma_id or str(uuid.uuid4())
    ajan_rol = "hasta" if rol == "hasta" else "bakim_veren"
    with session.oturum(patient_id, ajan_rol, konusma_id, now=_zaman(istemci_zamani), user_jwt=user_jwt):
        if rol == "hasta":
            return await _hasta_sohbeti(patient_id, metin, konusma_id)
        return await _refakatci_sohbeti(patient_id, metin, konusma_id)


async def sohbet(rol: str, patient_id: str, metin: str, konusma_id: str | None = None,
                 istemci_zamani: str | None = None, user_jwt: str | None = None) -> dict:
    """POST /chat'in cekirdegi. Cevap: konusma_id, konusma_metni, ekran_metni, kaynaklar, eylemler."""
    cevap, _ = await sohbet_ayrintili(rol, patient_id, metin, konusma_id, istemci_zamani, user_jwt)
    return cevap


# ------------------------------------------------------------------ gozetim
def _rules(patient_id: str) -> dict | None:
    try:
        from myosa.rules import engine
    except Exception as e:
        log.warning("kural motoru yok: %s", e)
        return None
    return engine.evaluate(patient_id)


async def run_surveillance(patient_id: str, kural_sonucu: dict | None = None) -> dict:
    """Gozetim ajani: bildirim_yaz (sari/turuncu) ve cikti_yaz (hasta) araclariyla calisir; KIRMIZI uretemez.
    Doner: {ozet, tool_calls, kural}."""
    kural = kural_sonucu
    if kural is None:
        with session.oturum(patient_id, "sistem", now=session.now()):
            kural = await asyncio.to_thread(_rules, patient_id)
    conv = f"gozetim-{uuid.uuid4().hex[:8]}"
    ozet, calls = "", []
    try:
        result = await run_agent("gozetim", patient_id, "Düzenli kontrol: durumu değerlendir.", conv)
        ozet, calls = str(result.final_output or "").strip(), tool_calls_of(result)
    except Exception as e:
        if _kritik_hata(e):
            raise
        log.exception("gozetim ajani hata verdi")
        ozet = f"Gözetim ajanı çalışamadı: {e}"
    return {"ozet": ozet, "tool_calls": calls, "kural": kural}


# ------------------------------------------------------------------ aksam raporu (ajan yolu; /events deterministik yazar)
async def run_evening_report(patient_id: str) -> dict:
    if not mcp_pool.server_available("rapor"):
        return {"ok": False, "error": "not_found", "message": "rapor sunucusu henüz yok"}
    conv = f"rapor-{uuid.uuid4().hex[:8]}"
    try:
        result = await run_agent("rapor", patient_id, "Bugünün aile raporunu hazırla.", conv)
    except Exception as e:
        return {"ok": False, "error": "invalid", "message": f"rapor ajanı çalışamadı: {e}"}
    outs = tool_outputs_of(result).get("create_daily_family_report", [])
    rapor = outs[0] if outs else None
    if rapor is None:
        row = db.one("SELECT icerik FROM raporlar WHERE hasta_id=? AND tur='aksam' ORDER BY olusturuldu DESC LIMIT 1",
                     (patient_id,))
        if row:
            icerik = row["icerik"]
            rapor = json.loads(icerik) if isinstance(icerik, str) else icerik
    return {"ok": rapor is not None, "rapor": rapor, "ozet": str(result.final_output or "").strip(),
            "tool_calls": tool_calls_of(result)}
