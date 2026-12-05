"""Ortam degiskenleri. .env dosyasi varsa okunur (repoya girmez)."""
import os
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]          # .../ai
PKG_ROOT = AI_ROOT / "myosa"
SCHEMA_PATH = PKG_ROOT / "data" / "schema.sql"


def _load_dotenv() -> None:
    env = AI_ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


def get(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    return v if v not in (None, "") else default


def db_path() -> str:
    return get("REFAKAT_DB_PATH", str(PKG_ROOT / "data" / "myosa.db"))


LLM_BASE_URL = get("LLM_BASE_URL", "https://api.together.ai/v1")
LLM_API_KEY = get("LLM_API_KEY")
LLM_MODEL = get("LLM_MODEL", "meta-models/Muse-Glimmer-30B")
