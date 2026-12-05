"""Toplu yazim yardimcisi (seed, wearable_sim, rehber yukleme).

Supabase'de her ``db.execute`` bir HTTP istegidir; bu yuzden satirlar gruplanip cok satirli
``INSERT ... VALUES (...),(...)`` ile gonderilir. Ayni SQL sqlite'ta da calisir.
"""
import json
from typing import Any, Sequence

from myosa.common import db

GRUP = 200          # istek basina en cok satir
MAX_PARAM = 900     # eski sqlite surumlerinin 999 degisken sinirinin altinda kal


def _deger(v: Any) -> Any:
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v


def toplu_ekle(tablo: str, kolonlar: Sequence[str], satirlar: Sequence[Sequence[Any]], grup: int = GRUP) -> int:
    """satirlar: kolon sirasinda deger listeleri. Eklenen satir sayisini doner."""
    if not satirlar:
        return 0
    grup = max(1, min(grup, MAX_PARAM // len(kolonlar)))
    ph = "(" + ",".join("?" for _ in kolonlar) + ")"
    toplam = 0
    for i in range(0, len(satirlar), grup):
        parca = satirlar[i:i + grup]
        sql = f"INSERT INTO {tablo} ({', '.join(kolonlar)}) VALUES " + ",".join([ph] * len(parca))
        db.execute(sql, [_deger(v) for r in parca for v in r])
        toplam += len(parca)
    return toplam
