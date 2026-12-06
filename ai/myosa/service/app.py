"""Myosa AI servisi (FastAPI). Sozlesme: docs/api.md.

Uclar: ``POST /chat`` (JWT ile), ``POST /events`` (paylasilan gizli anahtar ile), ``GET /health``.
Eski gelistirme uclari (patient_id alir, kimlik dogrulamaz) yalnizca ``MYOSA_DEV_ENDPOINTS=1`` iken acilir.
Calistirma:  uvicorn myosa.service.app:app --port 8000
"""
import asyncio
import contextlib
import hmac
import logging
import os
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from myosa.ajanlar import mcp_pool, orchestrator
from myosa.common import config, db, kaynak, supabase
from myosa.service import olaylar, scheduler

log = logging.getLogger("myosa.servis")

# Kok logger WARNING'de; myosa'nin INFO satirlari (or. sohbet sureleri) Render loglarina dussun diye.
_myosa_log = logging.getLogger("myosa")
if not _myosa_log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    _myosa_log.addHandler(_h)
    _myosa_log.setLevel(logging.INFO)


# ------------------------------------------------------------------ modeller
class ChatIstek(BaseModel):
    rol: Literal["hasta", "refakatci"]
    metin: str
    istemci_zamani: str | None = None
    konusma_id: str | None = None


class OlayIstek(BaseModel):
    tip: str
    hasta_id: str
    zaman: str | None = None
    veri: dict = {}


# ------------------------------------------------------------------ kimlik
def _bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parca = authorization.split(None, 1)
    if len(parca) == 2 and parca[0].lower() == "bearer" and parca[1].strip():
        return parca[1].strip()
    return None


async def kimlik_dogrula(authorization: str | None, rol: str) -> tuple[str, str]:
    """(hasta_id, jwt). 401: JWT yok/gecersiz; 403: bagli hasta yok; 502: Supabase hatasi."""
    jwt = _bearer(authorization)
    if not jwt:
        raise HTTPException(401, "JWT gerekli")
    try:
        user_id = await asyncio.to_thread(supabase.kullanici_id, jwt)
        if not user_id:
            raise HTTPException(401, "JWT geçersiz")
        hasta_id = await asyncio.to_thread(kaynak.hasta_bul, user_id, rol)
    except (supabase.SupabaseHatasi, db.DbHatasi) as e:
        log.error("kimlik dogrulama: %s", e)
        raise HTTPException(502, "Supabase'e ulaşılamadı") from e
    if not hasta_id:
        raise HTTPException(403, "Bu kullanıcıya bağlı hasta yok")
    return hasta_id, jwt


def secret_dogru(gelen: str | None) -> bool:
    """Paylasilan gizli anahtar. Ayarli degilse yalniz SQLite + MYOSA_DEV_AUTH=1 ile gecilir."""
    beklenen = config.shared_secret()
    if not beklenen:
        return config.backend() == "sqlite" and config.get("MYOSA_DEV_AUTH") == "1"
    return hmac.compare_digest((gelen or "").encode(), beklenen.encode())


# ------------------------------------------------------------------ uygulama
@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    if config.backend() == "sqlite":
        db.init_schema()
    tasks = scheduler.start() if scheduler.enabled() else []
    yield
    for t in tasks:
        t.cancel()


def uygulama_olustur() -> FastAPI:
    app = FastAPI(title="Myosa AI servisi", lifespan=lifespan)

    @app.exception_handler(StarletteHTTPException)
    async def _http_hata(_: Request, e: StarletteHTTPException):
        return JSONResponse({"hata": e.detail, "detail": e.detail}, status_code=e.status_code)

    @app.exception_handler(supabase.SupabaseHatasi)
    @app.exception_handler(db.DbHatasi)
    async def _veri_hatasi(_: Request, e: Exception):
        log.error("veri katmani hatasi: %s", e)
        return JSONResponse({"hata": "Supabase hatası"}, status_code=502)

    @app.get("/", include_in_schema=False)
    def _root():
        return RedirectResponse("/docs")

    @app.get("/health")
    async def health():
        return {"ok": True, "arac_modu": config.arac_modu(),
                "sunucular": [n for n in mcp_pool.SERVER_NAMES if mcp_pool.server_available(n)]}

    @app.post("/chat")
    async def chat(b: ChatIstek, authorization: str | None = Header(None)):
        hasta_id, jwt = await kimlik_dogrula(authorization, b.rol)
        return await orchestrator.sohbet(b.rol, hasta_id, b.metin, b.konusma_id, b.istemci_zamani, jwt)

    @app.post("/events", status_code=202)
    async def events(request: Request, tasks: BackgroundTasks, x_myosa_secret: str | None = Header(None)):
        # Gövde doğrulamasından önce: anahtarı olmayan istek gövdenin şeklini öğrenmesin (422 yerine 401).
        if not secret_dogru(x_myosa_secret):
            raise HTTPException(401, "Geçersiz gizli anahtar")
        try:
            b = OlayIstek.model_validate(await request.json())
        except Exception as e:
            raise HTTPException(422, f"Geçersiz olay gövdesi: {e}")
        tasks.add_task(olaylar.isle, b.tip, b.hasta_id, b.zaman, b.veri)
        return {"durum": "kabul_edildi"}

    if os.environ.get("MYOSA_DEV_ENDPOINTS") == "1":
        from myosa.service import dev_uclari
        dev_uclari.ekle(app)
    return app


app = uygulama_olustur()
