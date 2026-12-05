"""Kucuk ortak yardimcilar."""
import json
import re
import unicodedata
from typing import Any


def parse_tool_output(x: Any) -> Any:
    """SDK'nin arac ciktisini (str / {'type':'text','text':...} / liste) JSON'a cevirir; olmazsa oldugu gibi."""
    if isinstance(x, str):
        s = x.strip()
        if s[:1] in "{[":
            try:
                return parse_tool_output(json.loads(s))
            except Exception:
                return x
        return x
    if isinstance(x, dict) and x.get("type") == "text" and "text" in x:
        return parse_tool_output(x["text"])
    if isinstance(x, list) and len(x) == 1:
        return parse_tool_output(x[0])
    return x


def norm(text: str) -> str:
    """Eslestirme icin: kucuk harf, Turkce karakterleri ASCII'ye indir."""
    text = (text or "").replace("İ", "i").replace("I", "ı").lower()
    table = str.maketrans({"ı": "i", "ç": "c", "ğ": "g", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})
    text = text.translate(table)
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c))


def find_key(obj: Any, keys: tuple[str, ...]) -> Any:
    """Ic ice yapida ilk eslesen anahtarin degerini bulur (sozlesme farklarina dayanikli olmak icin)."""
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and obj[k] not in (None, "", [], {}):
                return obj[k]
        for v in obj.values():
            r = find_key(v, keys)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, keys)
            if r is not None:
                return r
    return None


def find_dicts(obj: Any, required: tuple[str, ...]) -> list[dict]:
    """Verilen anahtarlardan en az biri olan butun sozlukleri toplar."""
    out: list[dict] = []
    if isinstance(obj, dict):
        if any(k in obj for k in required):
            out.append(obj)
        for v in obj.values():
            out.extend(find_dicts(v, required))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(find_dicts(v, required))
    return out


def hhmm(value: Any) -> str | None:
    m = re.search(r"(\d{1,2}):(\d{2})", str(value or ""))
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else None
