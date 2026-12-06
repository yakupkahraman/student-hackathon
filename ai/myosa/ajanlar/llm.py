"""Model olusturma. Gercek LLM: Meta Muse Glimmer 30B, OpenRouter uzerinden (OpenAI uyumlu Chat Completions).
LLM_BASE_URL sahte LLM'i (fake_llm) gosteriyorsa ayni yol kullanilir.

REFAKAT_REASONING_EFFORT: varsayilan 'low'. Glimmer'da dusunme kapatilamaz (OpenRouter: mandatory, en dusuk 'low',
saglayici varsayilani 'medium'); dusunme her model cagrisina gecikme ekledigi icin acikca en dusuge cekilir.
Saglayici parametreyi reddederse '' (bos) yapin.
"""
import os

from agents import ModelSettings, OpenAIChatCompletionsModel, set_tracing_disabled
from openai import AsyncOpenAI

from myosa.common import config

set_tracing_disabled(True)


def reasoning_effort() -> str | None:
    v = os.environ.get("REFAKAT_REASONING_EFFORT", "low")
    return v or None


def get_model_settings(temperature: float = 0.2) -> ModelSettings:
    eff = reasoning_effort()
    extra = {"reasoning_effort": eff} if eff else None
    return ModelSettings(temperature=temperature, extra_args=extra)


# Hastayla sohbet canli ve cesitli olmali; 0.2'de model her cevapta ayni teselli kalibina dusuyordu.
# Diger ajanlar (yonlendirme, cikarim, rapor) tutarli JSON/ozet uretsin diye dusuk kalir.
SOHBET_SICAKLIGI = 0.8


def get_model() -> OpenAIChatCompletionsModel:
    client = AsyncOpenAI(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY or "yok",   # sahte LLM anahtar istemez
        max_retries=1,
        timeout=float(os.environ.get("LLM_TIMEOUT", "30")),
    )
    return OpenAIChatCompletionsModel(model=config.LLM_MODEL, openai_client=client)
