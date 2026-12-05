"""Eski gelistirme uclari. patient_id ALIR ve kimlik dogrulamaz; bu yuzden yalnizca MYOSA_DEV_ENDPOINTS=1 iken
eklenir (app.uygulama_olustur). Uretimde KAPALI tutun."""
import asyncio
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from myosa.ajanlar import mcp_pool, orchestrator
from myosa.common import db, session
from myosa.service import olaylar


class HastaSohbet(BaseModel):
    patient_id: str
    text: str
    conversation_id: str | None = None


class SensorOlayi(BaseModel):
    patient_id: str
    event: dict


class SadeceHasta(BaseModel):
    patient_id: str


class Inceleme(BaseModel):
    patient_id: str
    decision: Literal["approve", "reject"]
    note: str | None = None


def _hasta_var(patient_id: str) -> None:
    if not db.one("SELECT id FROM hastalar WHERE id=?", (patient_id,)):
        raise HTTPException(404, f"hasta bulunamadı: {patient_id}")


async def _sohbet(rol: str, b: HastaSohbet) -> dict:
    _hasta_var(b.patient_id)
    cevap, ic = await orchestrator.sohbet_ayrintili(rol, b.patient_id, b.text, b.conversation_id)
    return {**cevap, "cevap": cevap["konusma_metni"], "ajan": "hasta" if rol == "hasta" else "bakim_veren",
            "conversation_id": cevap["konusma_id"], "tool_calls": ic.get("tool_calls", [])}


def ekle(app: FastAPI) -> None:
    @app.post("/chat/patient")
    async def chat_patient(b: HastaSohbet):
        return await _sohbet("hasta", b)

    @app.post("/chat/caregiver")
    async def chat_caregiver(b: HastaSohbet):
        return await _sohbet("refakatci", b)

    @app.post("/events/sensor")
    async def events_sensor(b: SensorOlayi):
        """Nabiz/konum yazar, sonra sinyal taramasini calistirir."""
        _hasta_var(b.patient_id)
        e = b.event
        ts = e.get("ts") or session.now_iso()
        saklanan = []
        if e.get("heart_rate") is not None or e.get("steps") is not None:
            db.insert("vitals", {"patient_id": b.patient_id, "ts": ts, "heart_rate": e.get("heart_rate"),
                                 "steps": e.get("steps")})
            saklanan.append("vitals")
        if e.get("lat") is not None and e.get("lon") is not None:
            db.insert("konumlar", {"hasta_id": b.patient_id, "zaman": ts, "enlem": e["lat"], "boylam": e["lon"],
                                   "bilinen_yer": e.get("label")})
            saklanan.append("konumlar")
        sonuc = await olaylar.isle("zamanlayici", b.patient_id, ts, {"is": "sinyal_tarama"})
        return {"saklanan": saklanan, "sonuc": sonuc}

    @app.post("/surveillance/run")
    async def surveillance_run(b: SadeceHasta):
        _hasta_var(b.patient_id)
        with session.oturum(b.patient_id, "sistem", now=session.now()):
            return await orchestrator.run_surveillance(b.patient_id)

    @app.post("/reports/daily")
    async def reports_daily(b: SadeceHasta):
        _hasta_var(b.patient_id)
        with session.oturum(b.patient_id, "sistem", now=session.now()):
            return await orchestrator.run_evening_report(b.patient_id)

    @app.get("/review-queue")
    async def review_queue(patient_id: str):
        _hasta_var(patient_id)
        return await mcp_pool.call_tool("aile", patient_id, "hafiza", "list_pending")

    @app.post("/review-queue/{memory_id}")
    async def review(memory_id: str, b: Inceleme):
        _hasta_var(b.patient_id)
        r = await mcp_pool.call_tool("aile", b.patient_id, "hafiza", "review_memory",
                                     {"memory_id": memory_id, "decision": b.decision, "note": b.note})
        if isinstance(r, dict) and r.get("ok") is False and r.get("error") == "not_found":
            raise HTTPException(404, r.get("message", "bulunamadı"))
        return r

    @app.get("/notifications")
    async def notifications(patient_id: str, limit: int = 50):
        _hasta_var(patient_id)
        b = await asyncio.to_thread(db.query, "SELECT * FROM bildirimler WHERE hasta_id=? "
                                    "ORDER BY olusturuldu DESC LIMIT ?", (patient_id, limit))
        c = await asyncio.to_thread(db.query, "SELECT * FROM hasta_ciktilari WHERE hasta_id=? "
                                    "ORDER BY olusturuldu DESC LIMIT ?", (patient_id, limit))
        return {"bildirimler": b, "hasta_ciktilari": c}
