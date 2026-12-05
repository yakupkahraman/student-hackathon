"""Yerel zamanlayici (yalnizca SQLite/gelistirme): REFAKAT_SCHEDULER=1. Supabase'de olaylar pg_cron'dan gelir,
bu yuzden orada calismaz. Her 15 dk sinyal_tarama, 30 dk'da sohbet daveti, 20:30'da aksam raporu."""
import asyncio
import logging
import os

from myosa.common import config, db, session
from myosa.service import olaylar

log = logging.getLogger("myosa.zamanlayici")
TARAMA_ARALIGI_S = 15 * 60
DAVET_ARALIGI_S = 30 * 60
RAPOR_SAATI = "20:30"


def enabled() -> bool:
    return os.environ.get("REFAKAT_SCHEDULER") == "1" and config.backend() == "sqlite"


def patient_ids() -> list[str]:
    return [str(r["id"]) for r in db.query("SELECT id FROM hastalar")]


async def _dongu(is_: str, aralik: int):
    while True:
        for hid in patient_ids():
            await olaylar.isle("zamanlayici", hid, session.now_iso(), {"is": is_})
        await asyncio.sleep(aralik)


async def _rapor_dongusu():
    son_gun = None
    while True:
        simdi = session.now()
        if simdi.strftime("%H:%M") >= RAPOR_SAATI and son_gun != simdi.date():
            son_gun = simdi.date()
            for hid in patient_ids():
                await olaylar.isle("zamanlayici", hid, simdi.isoformat(timespec="seconds"), {"is": "aksam_raporu"})
        await asyncio.sleep(60)


def start() -> list[asyncio.Task]:
    return [asyncio.create_task(_dongu("sinyal_tarama", TARAMA_ARALIGI_S)),
            asyncio.create_task(_dongu("sohbet_daveti_planla", DAVET_ARALIGI_S)),
            asyncio.create_task(_rapor_dongusu())]
