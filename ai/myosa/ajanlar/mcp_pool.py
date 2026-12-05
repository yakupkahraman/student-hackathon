"""Rol icin arac kumesini hazirlar. Yetkisiz araclar listede hic gorunmez.

Iki mod (``config.arac_modu()``):

* ``ici`` (varsayilan): sunucu modulleri servis surecinde import edilir; ``RefakatServer.araclar`` icindeki
  fonksiyonlar ``permissions.allowed`` ile suzulup Agents SDK ``FunctionTool`` olarak sarilir. Her MCP stdio sureci
  yaklasik 67 MB tuttugu icin (Render free: 512 MB) bellek acisindan tek yol budur. Oturum baglami
  (``session.oturum``) contextvar'dir; SDK senkron fonksiyonlari ``asyncio.to_thread`` ile cagirir ve bu,
  baglami kopyalar, yani hasta/rol/saat/JWT araca ulasir.
* ``surec``: her sunucu ayri stdio sureci (``MCPServerStdio``), oturum ortam degiskenleriyle gecer.

``arac_ortami`` her iki modda ayni arayuzu verir: ``async with arac_ortami(rol, hasta) as (mcp_servers, tools)``.
"""
import asyncio
import functools
import importlib
import json
import logging
import os
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

from agents import FunctionTool, function_tool
from agents.mcp import MCPServerStdio

from myosa.ajanlar.util import parse_tool_output
from myosa.common import config, permissions, session

log = logging.getLogger("myosa.arac")

SERVER_NAMES = ["hafiza", "bakim", "bildirim", "analiz", "giyilebilir", "konum", "kocluk", "rapor", "arastirma", "algi"]
_moduller: dict[str, Any] = {}


# ------------------------------------------------------------------ ortak
def server_exists(name: str) -> bool:
    return (config.PKG_ROOT / "mcp_servers" / name / "server.py").exists()


def _modul(name: str):
    """Sunucu modulunu (onbellekli) import eder; bozuksa None doner (diger sunucular calismaya devam eder)."""
    if name in _moduller:
        return _moduller[name]
    mod = None
    if server_exists(name):
        try:
            mod = importlib.import_module(f"myosa.mcp_servers.{name}.server")
        except Exception:
            log.exception("%s sunucusu import edilemedi", name)
    _moduller[name] = mod
    return mod


def server_available(name: str) -> bool:
    """Mevcut modda calistirilabilir mi (``ici``: import edilebilir; ``surec``: dosya var)."""
    if config.arac_modu() == "ici":
        mod = _modul(name)
        return mod is not None and hasattr(mod, "srv")
    return server_exists(name)


def make_tool_filter(role: str):
    def _filter(context, tool) -> bool:
        return permissions.allowed(role, context.server_name, tool.name)
    return _filter


# ------------------------------------------------------------------ ici mod
def _json_sarmala(fn):
    """Arac ciktisini JSON metne cevirir (SDK aksi halde Python repr'i verir); imza ve docstring korunur."""
    @functools.wraps(fn)
    def sarmal(*args, **kwargs):
        return json.dumps(fn(*args, **kwargs), ensure_ascii=False, default=str)
    return sarmal


def function_tools_for_role(role: str) -> list[FunctionTool]:
    """Rolun izinli araclari, FunctionTool olarak. Arac adlari MCP'dekiyle ayni."""
    tools: list[FunctionTool] = []
    for name in SERVER_NAMES:
        if name not in permissions.servers_for(role):
            continue
        mod = _modul(name)
        srv = getattr(mod, "srv", None) if mod else None
        if srv is None:
            continue
        for tool_name, fn in srv.araclar.items():
            if not permissions.allowed(role, name, tool_name):
                continue
            tools.append(function_tool(_json_sarmala(fn), name_override=tool_name,
                                       description_override=(fn.__doc__ or tool_name).strip(), strict_mode=False))
    return tools


# ------------------------------------------------------------------ surec modu
def server_env(role: str, patient_id: str, conversation_id: str | None) -> dict[str, str]:
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(config.AI_ROOT),
           "REFAKAT_PATIENT_ID": patient_id, "REFAKAT_AGENT_ROLE": role,
           "REFAKAT_CONVERSATION_ID": conversation_id or "",
           "REFAKAT_DB_PATH": config.db_path(), "REFAKAT_NOW": session.now_iso()}
    jwt = session.user_jwt()
    if jwt:
        env["MYOSA_USER_JWT"] = jwt
    for k in ("HOME", "LANG", "LC_ALL", "SYSTEMROOT", "TMPDIR", "MYOSA_DB_BACKEND", "SUPABASE_URL",
              "SUPABASE_SERVICE_KEY", "SUPABASE_PUBLISHABLE_KEY"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def _make_server(name: str, role: str, patient_id: str, conversation_id: str | None) -> MCPServerStdio:
    params = {"command": sys.executable, "args": ["-m", f"myosa.mcp_servers.{name}.server"],
              "env": server_env(role, patient_id, conversation_id), "cwd": str(config.AI_ROOT)}
    return MCPServerStdio(params=params, name=name, tool_filter=make_tool_filter(role),
                          cache_tools_list=True, client_session_timeout_seconds=20)


def servers_for_role(role: str, patient_id: str, conversation_id: str | None = None) -> list[MCPServerStdio]:
    """``surec`` modu: rolun stdio sunuculari (henuz baslatilmamis)."""
    names = [n for n in SERVER_NAMES if n in permissions.servers_for(role) and server_exists(n)]
    return [_make_server(n, role, patient_id, conversation_id) for n in names]


# ------------------------------------------------------------------ ortak arayuz
@asynccontextmanager
async def arac_ortami(role: str, patient_id: str, conversation_id: str | None = None):
    """(mcp_servers, tools) doner. ``ici``: tools dolu, mcp_servers bos; ``surec``: tersi."""
    if config.arac_modu() == "ici":
        yield [], function_tools_for_role(role)
        return
    async with AsyncExitStack() as stack:
        servers = [await stack.enter_async_context(s) for s in servers_for_role(role, patient_id, conversation_id)]
        yield servers, []


async def call_tool(role: str, patient_id: str, server: str, tool: str, args: dict | None = None,
                    conversation_id: str | None = None) -> Any:
    """Tek bir araci dogrudan cagirir (servis katmani icin). JSON doner. Iki modda da calisir."""
    if not server_exists(server):
        return {"ok": False, "error": "not_found", "message": f"{server} sunucusu yok"}
    if not permissions.allowed(role, server, tool):
        return {"ok": False, "error": "forbidden", "message": f"{role} rolu {server}.{tool} kullanamaz"}
    if config.arac_modu() == "ici":
        mod = _modul(server)
        fn = getattr(mod, "srv", None) and mod.srv.araclar.get(tool)
        if fn is None:
            return {"ok": False, "error": "not_found", "message": f"{server}.{tool} yok"}
        with session.oturum(patient_id, role, conversation_id, now=session.now(), user_jwt=session.user_jwt()):
            return await asyncio.to_thread(fn, **(args or {}))      # to_thread baglami kopyalar
    srv = _make_server(server, role, patient_id, conversation_id)
    async with srv:
        res = await srv.call_tool(tool, args or {})
    text = res.content[0].text if res.content else "{}"
    try:
        return json.loads(text)
    except Exception:
        return parse_tool_output(text)
