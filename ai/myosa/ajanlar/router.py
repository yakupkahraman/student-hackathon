"""Yonlendirici: girdiyi hangi ajanin isleyecegine karar verir (yapilandirilmis cikti).
Modelden sadece JSON istenir; bozuksa deterministik anahtar kelime kurallarina dusulur."""
import json
import re
from typing import Literal

from agents import Agent, Runner
from pydantic import BaseModel, ValidationError

from myosa.ajanlar import llm, prompts
from myosa.ajanlar.util import norm


class RouterDecision(BaseModel):
    ajan: Literal["hasta", "bakim_veren", "gozetim", "rapor"]
    niyet: str
    aciliyet: Literal["dusuk", "orta", "yuksek"]
    gerekce: str
    kaynak: str = "model"          # "model" | "kural_yedek"


_ACIL = re.compile(r"kayboldum|yardim|dustum|korkuyorum|nerdeyim|nerede\w*yim|bulamiyorum|agri|nefes")


def fallback_decision(kaynak: str, metin: str = "", olay: dict | None = None) -> RouterDecision:
    t = norm(metin)
    olay = olay or {}
    if kaynak == "caregiver":
        return RouterDecision(ajan="bakim_veren", niyet="bakim verenin sorusu", aciliyet="dusuk",
                              gerekce="Kaynak bakim veren.", kaynak="kural_yedek")
    if kaynak == "sensor":
        acil = "yuksek" if olay.get("needs_agent") or olay.get("restlessness") else "orta"
        return RouterDecision(ajan="gozetim", niyet="sensor olayi", aciliyet=acil,
                              gerekce="Kaynak sensor.", kaynak="kural_yedek")
    if kaynak == "scheduler":
        if "rapor" in t or str(olay.get("tur", "")) == "rapor":
            return RouterDecision(ajan="rapor", niyet="aksam raporu", aciliyet="dusuk",
                                  gerekce="Zamanlayici rapor.", kaynak="kural_yedek")
        return RouterDecision(ajan="gozetim", niyet="periyodik kontrol", aciliyet="dusuk",
                              gerekce="Zamanlayici kontrolu.", kaynak="kural_yedek")
    acil = "yuksek" if _ACIL.search(t) else "dusuk"
    niyet = ("ilac sorusu" if re.search(r"ilac|ictim|hap", t) else
             "kisi sorusu" if re.search(r"\bkim\b", t) else
             "gunluk program" if re.search(r"ne yapiyordum|siradaki|program", t) else
             "yon/eve donus" if re.search(r"\beve\b|kayboldum|nerde", t) else "sohbet")
    return RouterDecision(ajan="hasta", niyet=niyet, aciliyet=acil, gerekce="Hasta mesaji.", kaynak="kural_yedek")


def parse_decision(text: str) -> RouterDecision:
    """Model ciktisindan JSON'u cikarir ve dogrular. Basarisizsa ValueError."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("JSON bulunamadi")
    try:
        data = json.loads(m.group(0))
        data.pop("kaynak", None)
        return RouterDecision(**data)
    except (json.JSONDecodeError, ValidationError, TypeError) as e:
        raise ValueError(str(e)) from e


async def _ask_model(payload: dict) -> str:
    agent = Agent(name="router", instructions=prompts.router(), model=llm.get_model(),
                  model_settings=llm.get_model_settings())
    res = await Runner.run(agent, json.dumps(payload, ensure_ascii=False), max_turns=2)
    return str(res.final_output or "")


async def route(kaynak: str, metin: str = "", olay: dict | None = None) -> RouterDecision:
    """kaynak: patient | caregiver | sensor | scheduler"""
    payload = {"kaynak": kaynak, "metin": metin, "olay": olay or {}}
    try:
        return parse_decision(await _ask_model(payload))
    except Exception:
        return fallback_decision(kaynak, metin, olay)
