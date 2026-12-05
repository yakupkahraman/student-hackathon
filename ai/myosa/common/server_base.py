"""MCP sunuculari icin ortak kalip.

Ornek:
    from myosa.common.server_base import RefakatServer
    srv = RefakatServer("hafiza")

    @srv.tool()                      # okuma araci
    def find_person(name: str) -> dict: ...

    @srv.tool(write=True)            # yazma araci: basariliysa denetim kaydi birakir
    def propose_memory(content: str) -> dict: ...

    if __name__ == "__main__":
        srv.run()

Her cagri once rol iznini kontrol eder; izin yoksa err("forbidden") doner.
Araclar sade fonksiyon olarak da cagrilabilir (testlerde dogrudan cagirin).

Tek surecte arac modu icin: ``srv.araclar`` {arac_adi: SARMALANMIS fonksiyon} sozlugudur (izin kontrolu ve
denetim kaydi dahil, imza ve docstring korunur); ``srv.yazma`` yazma araclarinin (write=True) adlari kumesidir.
"""
import functools
from typing import Callable

from mcp.server.mcpserver import MCPServer

from . import audit, db, permissions, session
from .errors import err


class RefakatServer:
    def __init__(self, name: str, instructions: str | None = None):
        self.name = name
        self.mcp = MCPServer(name, instructions=instructions) if instructions else MCPServer(name)
        self.araclar: dict[str, Callable] = {}
        self.yazma: set[str] = set()

    def tool(self, write: bool = False) -> Callable:
        def deco(fn: Callable) -> Callable:
            @functools.wraps(fn)
            def wrapper(*args, **kwargs):
                s = session.current()
                if not permissions.allowed(s.agent_role, self.name, fn.__name__):
                    return err("forbidden", f"'{s.agent_role}' rolu {self.name}.{fn.__name__} aracini kullanamaz")
                result = fn(*args, **kwargs)
                if write and isinstance(result, dict) and result.get("ok"):
                    audit.record(self.name, fn.__name__, {"args": kwargs or list(args), "result": result})
                return result

            self.mcp.tool()(wrapper)
            self.araclar[fn.__name__] = wrapper
            if write:
                self.yazma.add(fn.__name__)
            return wrapper
        return deco

    def run(self) -> None:
        db.init_schema()
        self.mcp.run(transport="stdio")
