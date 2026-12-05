"""Supabase Auth ve RPC yardimcilari (REST, httpx).

* ``kullanici_id(jwt)``: JWT'yi Supabase Auth'a sorar, kullanici uuid'sini doner (gecersizse None).
* ``rpc(ad, govde, jwt=None)``: ``POST /rest/v1/rpc/<ad>``. jwt verilirse kullanicinin kimligiyle
  (RLS ve auth.uid() gecerli), yoksa service key ile.
Gelistirme: backend sqlite ve MYOSA_DEV_AUTH=1 iken ``kullanici_id("dev:<id>")`` -> ``<id>``.
Supabase arka ucunda bu yol kapalidir.
"""
from typing import Any

import httpx

from . import config

TIMEOUT_S = 15.0


class SupabaseHatasi(RuntimeError):
    def __init__(self, mesaj: str, durum: int | None = None):
        super().__init__(mesaj)
        self.durum = durum


def _ayar() -> tuple[str, str]:
    url, key = config.supabase_url(), config.supabase_service_key()
    if not (url and key):
        raise SupabaseHatasi("SUPABASE_URL / SUPABASE_SERVICE_KEY tanimli degil")
    return url, key


def kullanici_id(jwt: str | None) -> str | None:
    if not jwt:
        return None
    if jwt.startswith("dev:") and config.backend() == "sqlite" and config.get("MYOSA_DEV_AUTH") == "1":
        return jwt[4:] or None
    if config.backend() == "sqlite" and not (config.supabase_url() and config.supabase_service_key()):
        return None                      # yerelde dogrulanacak Auth yok
    url, key = _ayar()
    apikey = config.supabase_publishable_key() or key
    try:
        r = httpx.get(f"{url}/auth/v1/user", headers={"apikey": apikey, "Authorization": f"Bearer {jwt}"},
                      timeout=TIMEOUT_S)
    except httpx.HTTPError as e:
        raise SupabaseHatasi(f"Supabase Auth'a ulasilamadi: {e}") from e
    if r.status_code in (401, 403):
        return None
    if r.status_code >= 400:
        raise SupabaseHatasi(f"Auth sorgusu basarisiz ({r.status_code})", r.status_code)
    return (r.json() or {}).get("id")


def rpc(ad: str, govde: dict | None = None, jwt: str | None = None) -> Any:
    url, key = _ayar()
    try:
        r = httpx.post(
            f"{url}/rest/v1/rpc/{ad}", json=govde or {}, timeout=TIMEOUT_S,
            headers={"apikey": (config.supabase_publishable_key() or key) if jwt else key,
                     "Authorization": f"Bearer {jwt or key}", "Content-Type": "application/json"},
        )
    except httpx.HTTPError as e:
        raise SupabaseHatasi(f"{ad} cagrisina ulasilamadi: {e}") from e
    if r.status_code >= 400:
        try:
            j = r.json()
            ayrinti = j.get("message") or j.get("hint") or r.text
        except Exception:
            ayrinti = r.text
        raise SupabaseHatasi(f"{ad} basarisiz ({r.status_code}): {ayrinti}", r.status_code)
    return r.json() if r.content else None
