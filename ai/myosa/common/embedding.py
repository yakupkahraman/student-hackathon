"""Basit, bagimliliksiz metin vektoru (hashing trick). Turkce karakterleri korur.

Gercek ortamda intfloat/multilingual-e5-small ile degistirilebilir; arayuz ayni kalir:
    embed(text) -> list[float],  cosine(a, b) -> float
"""
import hashlib
import math
import re
import unicodedata

DIM = 256
_STOP = {"ve", "bir", "bu", "da", "de", "mi", "ne", "ile", "icin", "çok", "cok", "o", "ben", "sen", "bana", "beni"}


def _norm(text: str) -> list[str]:
    text = text.lower().replace("ı", "i").replace("İ", "i")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    toks = re.findall(r"[a-z0-9]+", text)
    return [t for t in toks if t not in _STOP and len(t) > 1]


def _features(text: str) -> list[str]:
    toks = _norm(text)
    feats = list(toks)
    for t in toks:                       # ek almis kelimeler icin kok yakinligi
        if len(t) > 4:
            feats.append("k:" + t[:4])
    return feats


def embed(text: str) -> list[float]:
    v = [0.0] * DIM
    for f in _features(text):
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        v[h % DIM] += 1.0 if (h >> 8) % 2 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
