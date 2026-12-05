"""Myosa sahte AI servisi.

docs/ARCHITECTURE.md §5 sözleşmesine uyar; gerçek AI servisi (ai/) hazır olana kadar
uygulamayı uçtan uca denemek için. Dil modeli yok: anahtar kelimeyle cevap verir.
Veriyi kullanıcının kendi JWT'siyle okur, yani RLS aynen geçerlidir.

Çalıştırma:  python3 scripts/mock_ai/server.py   (ayarlar app/dart_defines.json'dan okunur)
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KOK = pathlib.Path(__file__).resolve().parents[2]


def _ayarlar() -> tuple[str, str]:
    url = os.environ.get("SUPABASE_URL")
    anahtar = os.environ.get("SUPABASE_PUBLISHABLE_KEY")
    if not (url and anahtar):
        dosya = KOK / "app" / "dart_defines.json"
        if dosya.exists():
            veri = json.loads(dosya.read_text())
            url = url or veri.get("SUPABASE_URL")
            anahtar = anahtar or veri.get("SUPABASE_PUBLISHABLE_KEY")
    if not (url and anahtar):
        sys.exit("SUPABASE_URL ve SUPABASE_PUBLISHABLE_KEY gerekli (ortam ya da app/dart_defines.json).")
    return url.rstrip("/"), anahtar


SUPABASE_URL, YAYIN_ANAHTARI = _ayarlar()
PORT = int(os.environ.get("PORT", "8787"))
ACIL_IFADELER = ["düştüm", "kayboldum", "yardım et", "imdat", "nerdeyim bilmiyorum", "neredeyim bilmiyorum"]


class Supabase:
    """Kullanıcının JWT'siyle PostgREST çağrıları."""

    def __init__(self, jwt: str):
        self.jwt = jwt

    def _istek(self, yol: str, govde: dict | None = None) -> object:
        istek = urllib.request.Request(
            f"{SUPABASE_URL}/rest/v1/{yol}",
            data=None if govde is None else json.dumps(govde).encode(),
            headers={
                "apikey": YAYIN_ANAHTARI,
                "Authorization": f"Bearer {self.jwt}",
                "Content-Type": "application/json",
            },
            method="GET" if govde is None else "POST",
        )
        with urllib.request.urlopen(istek, timeout=10) as cevap:
            metin = cevap.read().decode()
            return json.loads(metin) if metin else None

    def sec(self, tablo: str, **filtre: str) -> list[dict]:
        sorgu = urllib.parse.urlencode(filtre, safe="*,.():")
        return self._istek(f"{tablo}?{sorgu}")  # type: ignore[return-value]

    def rpc(self, ad: str, **parametre: object) -> object:
        return self._istek(f"rpc/{ad}", parametre)


def normallestir(metin: str) -> str:
    return re.sub(r"\s+", " ", metin.replace("İ", "i").replace("I", "ı").lower()).strip()


def saat(zaman: str) -> str:
    return datetime.fromisoformat(zaman).astimezone().strftime("%H:%M")


def belirtme(ad: str) -> str:
    unluler = "aeıioöuü"
    son = next((h for h in reversed(ad.lower()) if h in unluler), "e")
    ek = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[son]
    return f"{ad}'{'y' if ad[-1].lower() in unluler else ''}{ek}"


class Baglam:
    def __init__(self, db: Supabase, istemci_zamani: str | None):
        self.db = db
        hastalar = db.sec("hastalar", select="*", limit="1")
        if not hastalar:
            raise PermissionError("Bu kullanıcıya bağlı hasta yok")
        self.hasta = hastalar[0]
        self.profil = self.hasta.get("profil") or {}
        self.simdi = datetime.fromisoformat(istemci_zamani) if istemci_zamani else datetime.now().astimezone()
        self.bugun = self.simdi.date()

    @property
    def ad(self) -> str:
        return self.hasta["gercek_ad"].split()[0]

    def refakatciler(self) -> list[dict]:
        baglar = self.db.sec("baglantilar", select="refakatci_id,sira", hasta_id=f"eq.{self.hasta['id']}", order="sira")
        if not baglar:
            return []
        idler = ",".join(b["refakatci_id"] for b in baglar)
        profiller = {p["user_id"]: p for p in self.db.sec("profiller", select="*", user_id=f"in.({idler})")}
        return [profiller[b["refakatci_id"]] for b in baglar if b["refakatci_id"] in profiller]

    def ilac_durumu(self) -> list[tuple[dict, dict | None]]:
        saatler = self.db.sec("ilac_saatleri", select="*", hasta_id=f"eq.{self.hasta['id']}", order="saat")
        kayitlar = self.db.sec(
            "ilac_kayitlari", select="*", hasta_id=f"eq.{self.hasta['id']}", tarih=f"eq.{self.bugun.isoformat()}"
        )
        return [(s, next((k for k in kayitlar if k["ilac_saati_id"] == s["id"]), None)) for s in saatler]

    def bugunku_plan(self) -> list[dict]:
        bas = datetime.combine(self.bugun, datetime.min.time()).astimezone()
        return self.db.sec(
            "takvim",
            select="*",
            hasta_id=f"eq.{self.hasta['id']}",
            silindi="eq.false",
            baslangic=f"gte.{bas.isoformat()}",
            order="baslangic",
        )

    def bugunku_planlar(self) -> list[dict]:
        return [p for p in self.bugunku_plan() if datetime.fromisoformat(p["baslangic"]).astimezone().date() == self.bugun]

    def son_konum(self) -> dict | None:
        konumlar = self.db.sec("konumlar", select="*", hasta_id=f"eq.{self.hasta['id']}", order="zaman.desc", limit="1")
        return konumlar[0] if konumlar else None

    def son_eylem_kaydi(self) -> dict | None:
        kayitlar = self.db.sec("kayitlar", select="*", hasta_id=f"eq.{self.hasta['id']}", order="zaman.desc", limit="10")
        return next((k for k in kayitlar if (k.get("yapilandirilmis") or {}).get("eylem")), None)


def ara_eylemi(b: Baglam) -> list[dict]:
    refakatciler = b.refakatciler()
    if not refakatciler:
        return []
    r = refakatciler[0]
    return [{"tip": "ara", "kisi_adi": r["ad"].split()[0], "telefon": r.get("telefon")}]


def hasta_cevabi(b: Baglam, metin: str) -> tuple[str, list[dict]]:
    m = normallestir(metin)

    if any(i in m for i in ACIL_IFADELER):
        # Uygulama K2 ile acil zincirini zaten başlattı; burada yalnızca sakinleştiririz.
        return ("Buradayım. Yardım çağırdım, yakınların haberdar ediliyor. Olduğun yerde kal.", [{"tip": "acil_basladi"}])

    soru = m.endswith("?") or bool(re.search(r"\bm[ıiuü]\b", m))

    for kisi in b.profil.get("vefat_eden_yakinlar", []):
        if normallestir(kisi["ad"]) in m:
            return (kisi.get("sorulursa", f"{kisi['ad']} hakkında konuşmak ister misin?"), [])

    for kisi in b.profil.get("aile", []):
        if normallestir(kisi["ad"]) in m and not re.search(r"\bara", m):
            aranabilir = any(e["kisi_adi"] == kisi["ad"] for e in ara_eylemi(b))
            ek = f" İstersen {belirtme(kisi['ad'])} arayalım." if aranabilir else ""
            # Profil 3. tekil şahısla tutuluyor ("oğlu"); hastaya 2. tekil ("oğlun") söylenir.
            return (f"{kisi['ad']} senin {kisi['yakinlik']}n. {kisi.get('not', '')}{ek}".strip(), [])

    if ("içtim" in m or "aldım" in m) and not soru:
        en_yakin = None
        for s, kayit in b.ilac_durumu():
            h, dk, *_ = map(int, s["saat"].split(":"))
            fark = abs((b.simdi.hour * 60 + b.simdi.minute) - (h * 60 + dk))
            if fark <= 180 and (en_yakin is None or fark < en_yakin[0]):
                en_yakin = (fark, s)
        if en_yakin is None:
            return ("Şu saatte bekleyen bir ilacın görünmüyor. Bir sonraki ilaç saatinde hatırlatırım.", [])
        s = en_yakin[1]
        sonuc = b.db.rpc("ilac_alindi", ilac_saati_id=s["id"], kaynak="hasta_beyan")
        if isinstance(sonuc, dict) and sonuc.get("durum") == "zaten_alindi":
            return (f"{s['etiket'].capitalize()} bugün zaten içilmiş (saat {saat(sonuc['zaman'])}). Tekrar içmene gerek yok.", [])
        return (f"Tamam, {s['etiket']} için not aldım. Teşekkürler.", [])

    if "ilaç" in m or "içtim" in m:
        parcalar = []
        for s, kayit in b.ilac_durumu():
            parcalar.append(
                f"{s['etiket']} saat {s['saat'][:5]}: " + (f"içtin (saat {saat(kayit['alindi_zamani'])})" if kayit else "henüz içilmedi")
            )
        return ("Bugünkü ilaçların: " + "; ".join(parcalar) + "." if parcalar else "Bugün için kayıtlı ilaç saatin yok.", [])

    if "nerede" in m or "nerde" in m:
        konum = b.son_konum()
        if konum and konum.get("bilinen_yer"):
            return (f"Şu an {konum['bilinen_yer']} civarındasın. Her şey yolunda.", [])
        return ("Tam yerini bilemiyorum. İstersen yakınını arayalım.", [])

    if "ne yapıyordum" in m or "ne yapacaktım" in m:
        kayit = b.son_eylem_kaydi()
        if kayit:
            eylem = kayit["yapilandirilmis"]["eylem"]
            return (f"En son saat {saat(kayit['zaman'])} sularında konuştuk. Notum şöyle: {eylem}. Kontrol etmek ister misin?", [])

    if "bugün" in m or "plan" in m or "ne yapıyordum" in m or "ne yapacağım" in m:
        planlar = [p for p in b.bugunku_planlar() if datetime.fromisoformat(p["baslangic"]).astimezone() >= b.simdi]
        if planlar:
            p = planlar[0]
            yer = f", {p['yer_adi']}" if p.get("yer_adi") else ""
            return (f"Sıradaki planın saat {saat(p['baslangic'])}'te {p['baslik']}{yer}.", [])
        return ("Bugün için başka planın yok. Dinlenebilirsin.", [])

    if re.search(r"\bara", m) or "konuşmak istiyorum" in m:
        eylemler = ara_eylemi(b)
        if eylemler:
            return (f"{belirtme(eylemler[0]['kisi_adi'])} arıyorum.", eylemler)

    return (f"Seni dinliyorum {b.ad}. Bugünkü planını ya da ilaçlarını sorabilirsin.", [])


def refakatci_cevabi(b: Baglam, metin: str) -> tuple[str, list[dict]]:
    m = normallestir(metin)
    bas = datetime.combine(b.bugun, datetime.min.time()).astimezone().isoformat()
    bildirimler = b.db.sec(
        "bildirimler", select="seviye,baslik,olusturuldu", hasta_id=f"eq.{b.hasta['id']}", olusturuldu=f"gte.{bas}", order="olusturuldu.asc"
    )
    ilaclar = b.ilac_durumu()
    konum = b.son_konum()

    if "ilaç" in m:
        satirlar = [f"{s['saat'][:5]} {s['etiket']}: " + ("alındı" if k else "teyit yok") for s, k in ilaclar]
        return ("Bugünkü ilaçlar — " + "; ".join(satirlar) + ".", [])

    if "nerede" in m or "konum" in m:
        if konum:
            yer = konum.get("bilinen_yer") or ("güvenli bölgede" if konum.get("bolge_ici") else "güvenli bölge dışında")
            return (f"Son konum saat {saat(konum['zaman'])}: {yer}.", [])
        return ("Henüz konum bilgisi yok.", [])

    alinan = sum(1 for _, k in ilaclar if k)
    yer = (konum or {}).get("bilinen_yer") or "bilinmiyor"
    uyari = (
        f"Bugün {len(bildirimler)} uyarı oluştu; en sonuncusu: {bildirimler[-1]['baslik']}."
        if bildirimler
        else "Bugün uyarı oluşmadı."
    )
    return (
        f"{b.ad} için bugünün özeti: {uyari} İlaçlardan {alinan}/{len(ilaclar)} teyit edildi. "
        f"Son bilinen yer: {yer}. Bu bir gözlem özetidir; endişeniz varsa doktorunuza danışın.",
        [],
    )


class Isleyici(BaseHTTPRequestHandler):
    def _json(self, kod: int, govde: dict) -> None:
        veri = json.dumps(govde, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(veri)))
        self.end_headers()
        self.wfile.write(veri)

    def do_GET(self) -> None:  # noqa: N802
        self._json(200, {"durum": "ok", "servis": "myosa-mock-ai"})

    def do_POST(self) -> None:  # noqa: N802
        uzunluk = int(self.headers.get("Content-Length", 0))
        try:
            istek = json.loads(self.rfile.read(uzunluk) or b"{}")
        except json.JSONDecodeError:
            return self._json(400, {"hata": "geçersiz JSON"})

        if self.path == "/events":
            # Gerçek servis burada arka planda çalışır; mock yalnızca kabul eder.
            return self._json(202, {"durum": "kabul_edildi"})

        if self.path != "/chat":
            return self._json(404, {"hata": "bilinmeyen yol"})

        yetki = self.headers.get("Authorization", "")
        if not yetki.startswith("Bearer "):
            return self._json(401, {"hata": "JWT gerekli"})
        try:
            b = Baglam(Supabase(yetki.removeprefix("Bearer ")), istek.get("istemci_zamani"))
            uret = refakatci_cevabi if istek.get("rol") == "refakatci" else hasta_cevabi
            metin, eylemler = uret(b, istek.get("metin", ""))
        except urllib.error.HTTPError as e:
            return self._json(401 if e.code in (401, 403) else 502, {"hata": f"Supabase {e.code}"})
        except PermissionError as e:
            return self._json(403, {"hata": str(e)})

        self._json(
            200,
            {
                "konusma_id": istek.get("konusma_id") or str(uuid.uuid4()),
                "konusma_metni": metin,
                "ekran_metni": metin,
                "kaynaklar": [],
                "eylemler": eylemler,
            },
        )

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        sys.stderr.write(f"[mock-ai] {self.command} {self.path} {args[1] if len(args) > 1 else ''}\n")


if __name__ == "__main__":
    print(f"Myosa mock AI: http://127.0.0.1:{PORT}  (Supabase: {SUPABASE_URL})")
    ThreadingHTTPServer(("0.0.0.0", PORT), Isleyici).serve_forever()
