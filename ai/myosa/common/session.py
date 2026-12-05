"""Oturum baglami. Hasta kimligini MODEL degil OTURUM belirler.

Iki kaynak, bu sirayla:
  1. ``oturum(...)`` context manager'i (contextvars): tek surecte, istek basina; esli gorevler birbirine karismaz.
  2. Ortam degiskenleri (her MCP sunucusu stdio ile ayri surec olarak baslatildiginda):
     REFAKAT_PATIENT_ID, REFAKAT_AGENT_ROLE, REFAKAT_CONVERSATION_ID, REFAKAT_NOW, MYOSA_USER_JWT.
Hicbir aracin parametresi patient_id degildir.

``now()`` hastanin YEREL saatidir ve naive datetime'dir (HASTA_SAAT_DILIMI = Europe/Istanbul).
Context'e aware datetime verilirse bu dilime cevrilip naive yapilir.

    with session.oturum(hasta_id, "hasta", conversation_id="c1", user_jwt=jwt):
        ...
"""
import contextvars
import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config


@dataclass(frozen=True)
class Session:
    patient_id: str
    agent_role: str
    conversation_id: str | None


_ctx: contextvars.ContextVar[dict | None] = contextvars.ContextVar("myosa_oturum", default=None)


def _yerel_naive(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        dt = dt.astimezone(ZoneInfo(config.HASTA_SAAT_DILIMI)).replace(tzinfo=None)
    return dt


@contextmanager
def oturum(patient_id: str, role: str, conversation_id: str | None = None,
           now: datetime | str | None = None, user_jwt: str | None = None):
    """Bu blok icin oturumu (ve istenirse saati / kullanici JWT'sini) ayarlar."""
    if isinstance(now, str):
        now = datetime.fromisoformat(now)
    if now is not None:
        now = _yerel_naive(now)
    token = _ctx.set({
        "patient_id": patient_id, "role": role, "conversation_id": conversation_id,
        "now": now, "user_jwt": user_jwt,
    })
    try:
        yield
    finally:
        _ctx.reset(token)


def current() -> Session:
    c = _ctx.get()
    if c is not None:
        return Session(c["patient_id"], c["role"], c["conversation_id"])
    pid = os.environ.get("REFAKAT_PATIENT_ID")
    if not pid:
        raise RuntimeError("REFAKAT_PATIENT_ID tanimli degil: oturum baslatilmadan arac cagrilamaz")
    return Session(
        patient_id=pid,
        agent_role=os.environ.get("REFAKAT_AGENT_ROLE", "sistem"),
        conversation_id=os.environ.get("REFAKAT_CONVERSATION_ID") or None,
    )


def user_jwt() -> str | None:
    """Istegi yapan kullanicinin Supabase JWT'si (yoksa None)."""
    c = _ctx.get()
    if c is not None and c["user_jwt"]:
        return c["user_jwt"]
    return os.environ.get("MYOSA_USER_JWT") or None


def now() -> datetime:
    """Hastanin yerel saati (naive). Demo icin REFAKAT_NOW ile ya da oturum(now=...) ile sabitlenebilir."""
    c = _ctx.get()
    if c is not None and c["now"] is not None:
        return c["now"]
    fixed = os.environ.get("REFAKAT_NOW")
    if fixed:
        return _yerel_naive(datetime.fromisoformat(fixed))
    return datetime.now(ZoneInfo(config.HASTA_SAAT_DILIMI)).replace(tzinfo=None, microsecond=0)


def now_iso() -> str:
    return now().isoformat(timespec="seconds")


def today() -> str:
    return now().date().isoformat()
