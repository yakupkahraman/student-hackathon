"""MCP sunucusunu gercek stdio ile baslatip cagirmak icin yardimci.

    async with stdio_server("hafiza", role="hasta") as s:
        tools = await s.list_tools()
        res = await call(s, "find_person", {"name": "Elif"})
"""
import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from agents.mcp import MCPServerStdio

AI_ROOT = Path(__file__).resolve().parents[1]


def server_env(role: str, conversation_id: str = "test-conv") -> dict:
    env = {k: os.environ[k] for k in ("REFAKAT_DB_PATH", "REFAKAT_PATIENT_ID", "REFAKAT_NOW", "MYOSA_DB_BACKEND", "PATH") if k in os.environ}
    env.update({"REFAKAT_AGENT_ROLE": role, "REFAKAT_CONVERSATION_ID": conversation_id, "PYTHONPATH": str(AI_ROOT)})
    return env


@asynccontextmanager
async def stdio_server(name: str, role: str = "sistem"):
    params = {"command": sys.executable, "args": ["-m", f"myosa.mcp_servers.{name}.server"],
              "env": server_env(role), "cwd": str(AI_ROOT)}
    async with MCPServerStdio(params=params, name=name, client_session_timeout_seconds=20) as s:
        yield s


async def call(server, tool: str, args: dict) -> dict:
    res = await server.call_tool(tool, args)
    return json.loads(res.content[0].text)
