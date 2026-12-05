"""Model olusturma. Gercek LLM: OpenRouter uzerinden (OpenAI uyumlu Chat Completions), varsayilan Claude Haiku.
LLM_BASE_URL sahte LLM'i (fake_llm) gosteriyorsa ayni yol kullanilir.

REFAKAT_REASONING_EFFORT: varsayilan bos (dusunme kapali). Dusunme her model cagrisina gecikme ekler ve hasta ajani bir cevapta birkac kez cagirir;
hasta kisa ve hizli cevap bekler. Gerekirse 'low' verilebilir.
"""
import os

from agents import ModelSettings, OpenAIChatCompletionsModel, set_tracing_disabled
from openai import AsyncOpenAI

from myosa.common import config

set_tracing_disabled(True)


def reasoning_effort() -> str | None:
    v = os.environ.get("REFAKAT_REASONING_EFFORT", "")
    return v or None


def get_model_settings() -> ModelSettings:
    eff = reasoning_effort()
    extra = {"reasoning_effort": eff} if eff else None
    return ModelSettings(temperature=0.2, extra_args=extra)


def get_model() -> OpenAIChatCompletionsModel:
    client = AsyncOpenAI(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY or "yok",   # sahte LLM anahtar istemez
        max_retries=1,
        timeout=float(os.environ.get("LLM_TIMEOUT", "30")),
    )
    return OpenAIChatCompletionsModel(model=config.LLM_MODEL, openai_client=client)
