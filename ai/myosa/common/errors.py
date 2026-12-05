"""Yapilandirilmis donusler. Butun araclar ya ok(...) ya da err(...) doner."""
from typing import Any

CODES = {"not_found", "ambiguous", "already_taken", "forbidden", "insufficient_data", "invalid", "rate_limited"}


def ok(**data: Any) -> dict:
    return {"ok": True, **data}


def err(code: str, message: str, **extra: Any) -> dict:
    assert code in CODES, code
    return {"ok": False, "error": code, "message": message, **extra}
