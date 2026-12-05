"""Ortam degiskenleri. .env dosyasi varsa okunur (repoya girmez)."""
import os
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]          # .../ai
PKG_ROOT = AI_ROOT / "myosa"
SCHEMA_PATH = PKG_ROOT / "data" / "schema.sql"               # ai ic tablolari (SQLite)
ORTAK_SCHEMA_PATH = PKG_ROOT / "data" / "ortak_sqlite.sql"   # public tablolarin SQLite aynasi


def _load_dotenv() -> None:
    # Önce ai/.env, sonra depo kökündeki .env (ekip anahtarları köke koyabiliyor). Boş değerler
    # atlanır ki ai/.env'deki boş satır kökteki dolu değeri gölgelemesin.
    for env in (AI_ROOT / ".env", AI_ROOT.parent / ".env"):
        if not env.exists():
            continue
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


def get(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    return v if v not in (None, "") else default


def db_path() -> str:
    return get("REFAKAT_DB_PATH", str(PKG_ROOT / "data" / "myosa.db"))


# OpenRouter (OpenAI uyumlu). Haiku: hizli, Turkcesi iyi, arac cagirmada guvenilir ve ucuz.
LLM_BASE_URL = get("LLM_BASE_URL", "https://openrouter.ai/api/v1")
LLM_API_KEY = get("LLM_API_KEY")
LLM_MODEL = get("LLM_MODEL", "anthropic/claude-haiku-5.5")


# --- Supabase (tek veri kaynagi) -------------------------------------------
# Degerler import aninda degil, her cagrida okunur: testler monkeypatch.setenv kullanabilsin.
def supabase_url() -> str | None:
    v = get("SUPABASE_URL")
    return v.rstrip("/") if v else None


def supabase_service_key() -> str | None:
    return get("SUPABASE_SERVICE_KEY")


def supabase_publishable_key() -> str | None:
    return get("SUPABASE_PUBLISHABLE_KEY")


def shared_secret() -> str | None:
    return get("MYOSA_SHARED_SECRET")


def arac_modu() -> str:
    """'ici': araclar ayni surecte dogrudan cagrilir; 'surec': her sunucu ayri stdio sureci."""
    v = (get("MYOSA_ARAC_MODU", "ici") or "ici").lower()
    return v if v in ("ici", "surec") else "ici"


SUPABASE_URL = get("SUPABASE_URL")
SUPABASE_SERVICE_KEY = get("SUPABASE_SERVICE_KEY")
SUPABASE_PUBLISHABLE_KEY = get("SUPABASE_PUBLISHABLE_KEY")
MYOSA_SHARED_SECRET = get("MYOSA_SHARED_SECRET")
MYOSA_ARAC_MODU = arac_modu()
HASTA_SAAT_DILIMI = "Europe/Istanbul"


def backend() -> str:
    """'supabase' ya da 'sqlite'. MYOSA_DB_BACKEND ile zorlanabilir; yoksa URL + service key varsa supabase."""
    zorla = (get("MYOSA_DB_BACKEND") or "").lower()
    if zorla in ("supabase", "sqlite"):
        return zorla
    return "supabase" if (supabase_url() and supabase_service_key()) else "sqlite"
