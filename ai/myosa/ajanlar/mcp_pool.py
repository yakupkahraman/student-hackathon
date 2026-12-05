"""Rol icin MCP sunucularini (stdio alt surecleri) hazirlar. Yetkisiz araclar listede hic gorunmez."""
import json
import os
import sys
from typing import Any

from agents.mcp import MCPServerStdio

from myosa.common import config, permissions
from myosa.ajanlar.util import parse_tool_output

SERVER_NAMES = ["hafiza", "bakim", "bildirim", "analiz", "giyilebilir", "konum", "kocluk", "rapor", "arastirma", "algi"]


def server_exists(name: str) -> bool:
    return (config.PKG_ROOT / "mcp_servers" / name / "server.py").exists()


def server_env(role: str, patient_id: str, conversation_id: str | None) -> dict[str, str]:
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(config.AI_ROOT),
           "REFAKAT_PATIENT_ID": patient_id, "REFAKAT_AGENT_ROLE": role,
           "REFAKAT_CONVERSATION_ID": conversation_id or "",
           "REFAKAT_DB_PATH": config.db_path()}
    for k in ("REFAKAT_NOW", "HOME", "LANG", "LC_ALL", "SYSTEMROOT", "TMPDIR"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def make_tool_filter(role: str):
    def _filter(context, tool) -> bool:
        return permissions.allowed(role, context.server_name, tool.name)
    return _filter


def _make_server(name: str, role: str, patient_id: str, conversation_id: str | None) -> MCPServerStdio:
    params = {"command": sys.executable, "args": ["-m", f"myosa.mcp_servers.{name}.server"],
              "env": server_env(role, patient_id, conversation_id), "cwd": str(config.AI_ROOT)}
    return MCPServerStdio(params=params, name=name, tool_filter=make_tool_filter(role),
                          cache_tools_list=True, client_session_timeout_seconds=20)


def servers_for_role(role: str, patient_id: str, conversation_id: str | None = None) -> list[MCPServerStdio]:
    names = [n for n in SERVER_NAMES if n in permissions.servers_for(role) and server_exists(n)]
    return [_make_server(n, role, patient_id, conversation_id) for n in names]


async def call_tool(role: str, patient_id: str, server: str, tool: str, args: dict | None = None,
                    conversation_id: str | None = None) -> Any:
    """Tek bir araci dogrudan cagirir (servis katmani icin, ornegin aile onay kuyrugu). JSON doner."""
    if not server_exists(server):
        return {"ok": False, "error": "not_found", "message": f"{server} sunucusu yok"}
    if not permissions.allowed(role, server, tool):
        return {"ok": False, "error": "forbidden", "message": f"{role} rolu {server}.{tool} kullanamaz"}
    srv = _make_server(server, role, patient_id, conversation_id)
    async with srv:
        res = await srv.call_tool(tool, args or {})
    text = res.content[0].text if res.content else "{}"
    try:
        return json.loads(text)
    except Exception:
        return parse_tool_output(text)
