"""Oturum baglami. Hasta kimligini MODEL degil OTURUM belirler.

Her MCP sunucusu bir ajan oturumu icin stdio ile baslatilir ve kimlik
ortam degiskenlerinden gelir:
  REFAKAT_PATIENT_ID, REFAKAT_AGENT_ROLE, REFAKAT_CONVERSATION_ID, REFAKAT_NOW
Hicbir aracin parametresi patient_id degildir.
"""
import os
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Session:
    patient_id: str
    agent_role: str
    conversation_id: str | None


def current() -> Session:
    pid = os.environ.get("REFAKAT_PATIENT_ID")
    if not pid:
        raise RuntimeError("REFAKAT_PATIENT_ID tanimli degil: oturum baslatilmadan arac cagrilamaz")
    return Session(
        patient_id=pid,
        agent_role=os.environ.get("REFAKAT_AGENT_ROLE", "sistem"),
        conversation_id=os.environ.get("REFAKAT_CONVERSATION_ID") or None,
    )


def now() -> datetime:
    """Simdiki zaman. Demo icin REFAKAT_NOW ile sabitlenebilir (or. 2026-12-05T16:45)."""
    fixed = os.environ.get("REFAKAT_NOW")
    if fixed:
        return datetime.fromisoformat(fixed)
    return datetime.now().replace(microsecond=0)


def now_iso() -> str:
    return now().isoformat(timespec="seconds")


def today() -> str:
    return now().date().isoformat()
