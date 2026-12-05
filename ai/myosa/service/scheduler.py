"""Opsiyonel zamanlayici: her 15 dk gozetim, 20:30'da aksam raporu. REFAKAT_SCHEDULER=1 ile acilir."""
import asyncio
import logging
import os

from myosa.ajanlar import orchestrator
from myosa.common import db, session

log = logging.getLogger("myosa.zamanlayici")
SURVEILLANCE_EVERY_S = 15 * 60
REPORT_AT = "20:30"


def enabled() -> bool:
    return os.environ.get("REFAKAT_SCHEDULER") == "1"


def patient_ids() -> list[str]:
    return [r["id"] for r in db.query("SELECT id FROM patients")]


async def _surveillance_loop():
    while True:
        for pid in patient_ids():
            try:
                await orchestrator.run_surveillance(pid)
            except Exception:
                log.exception("gozetim hatasi")
        await asyncio.sleep(SURVEILLANCE_EVERY_S)


async def _report_loop():
    last_day = None
    while True:
        now = session.now()
        if now.strftime("%H:%M") >= REPORT_AT and last_day != now.date():
            last_day = now.date()
            for pid in patient_ids():
                try:
                    await orchestrator.run_evening_report(pid)
                except Exception:
                    log.exception("rapor hatasi")
        await asyncio.sleep(60)


def start() -> list[asyncio.Task]:
    return [asyncio.create_task(_surveillance_loop()), asyncio.create_task(_report_loop())]
