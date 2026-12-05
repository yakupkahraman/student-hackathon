"""Myosa AI servisi (frontend'in cagirdigi katman; backend DEGIL).

NOT: patient_id simdilik istek govdesinde / sorguda gelir. Backend kimlik dogrulamasi
eklenince patient_id oturumdan (JWT) alinacak; model hicbir zaman patient_id gormez.
Calistirma:  uvicorn myosa.service.app:app --port 8000
"""
import contextlib
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from myosa.ajanlar import mcp_pool, orchestrator
from myosa.common import db
from myosa.service import scheduler


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_schema()
    tasks = scheduler.start() if scheduler.enabled() else []
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="Myosa AI servisi", lifespan=lifespan)


@app.get("/", include_in_schema=False)
def _root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/docs")


class PatientChat(BaseModel):
    patient_id: str
    text: str
    conversation_id: str | None = None


class SensorEvent(BaseModel):
    patient_id: str
    event: dict


class PatientOnly(BaseModel):
    patient_id: str


class Review(BaseModel):
    patient_id: str
    decision: Literal["approve", "reject"]
    note: str | None = None


def _require_patient(patient_id: str) -> None:
    if not db.one("SELECT 1 AS x FROM patients WHERE id=?", (patient_id,)):
        raise HTTPException(404, f"hasta bulunamadı: {patient_id}")


@app.get("/health")
async def health():
    return {"ok": True, "sunucular": [n for n in mcp_pool.SERVER_NAMES if mcp_pool.server_exists(n)]}


@app.post("/chat/patient")
async def chat_patient(b: PatientChat):
    _require_patient(b.patient_id)
    return await orchestrator.handle_patient_message(b.patient_id, b.text, b.conversation_id)


@app.post("/chat/caregiver")
async def chat_caregiver(b: PatientChat):
    _require_patient(b.patient_id)
    return await orchestrator.handle_caregiver_message(b.patient_id, b.text, b.conversation_id)


@app.post("/events/sensor")
async def events_sensor(b: SensorEvent):
    _require_patient(b.patient_id)
    return await orchestrator.handle_sensor_event(b.patient_id, b.event)


@app.post("/surveillance/run")
async def surveillance_run(b: PatientOnly):
    _require_patient(b.patient_id)
    return await orchestrator.run_surveillance(b.patient_id)


@app.post("/reports/daily")
async def reports_daily(b: PatientOnly):
    _require_patient(b.patient_id)
    return await orchestrator.run_evening_report(b.patient_id)


@app.get("/review-queue")
async def review_queue(patient_id: str):
    _require_patient(patient_id)
    return await mcp_pool.call_tool("aile", patient_id, "hafiza", "list_pending")


@app.post("/review-queue/{memory_id}")
async def review(memory_id: str, b: Review):
    _require_patient(b.patient_id)
    r = await mcp_pool.call_tool("aile", b.patient_id, "hafiza", "review_memory",
                                 {"memory_id": memory_id, "decision": b.decision, "note": b.note})
    if isinstance(r, dict) and r.get("ok") is False and r.get("error") == "not_found":
        raise HTTPException(404, r.get("message", "bulunamadı"))
    return r


@app.get("/notifications")
async def notifications(patient_id: str, audience: str | None = None, limit: int = 50):
    _require_patient(patient_id)
    sql, params = "SELECT * FROM notifications WHERE patient_id=?", [patient_id]
    if audience:
        sql, params = sql + " AND audience=?", params + [audience]
    return {"bildirimler": db.query(sql + " ORDER BY rowid DESC LIMIT ?", params + [limit])}
