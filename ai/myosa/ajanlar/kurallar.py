"""Sohbet katmaninin deterministik kurallari (LLM gerektirmez): acil ifade, "ara" niyeti, yer beyani,
tekrar eden soru, eylem ozeti. Hepsi saf fonksiyon; veri disaridan verilir (test etmesi kolay)."""
import re

from myosa.ajanlar.util import norm
from myosa.common.embedding import cosine, embed

ACIL_IFADELER = ["düştüm", "kayboldum", "yardım et", "imdat", "nerdeyim bilmiyorum", "neredeyim bilmiyorum",
                 "yardım edin"]
ACIL_CEVAP = "Buradayım. Yardım çağırdım, yakınların haberdar ediliyor. Olduğun yerde kal."
TEKRAR_ESIGI = 0.6

_ACIL_N = [norm(x) for x in ACIL_IFADELER]
_ARA_KOKLER = {"ara", "arar", "arasana", "arayalim", "ariyim", "arayim", "arasam", "aramak", "arayabilir",
               "arayabilirsin", "arayin", "arasin"}


def _tokenlar(metin: str) -> list[str]:
    """norm + kesme isareti silinir ('ahmet'i' -> 'ahmeti'), alfasayisal parcalar."""
    return re.findall(r"[a-z0-9]+", norm(metin).replace("'", "").replace("’", ""))


# ------------------------------------------------------------------ acil
def acil_mi(metin: str) -> bool:
    m = norm(metin)
    return any(x in m for x in _ACIL_N)


# ------------------------------------------------------------------ soru
_SORU_KELIMELERI = {"ne", "nerede", "nerde", "neden", "nasil", "kim", "hangi", "kac", "niye", "nereye", "kimdi"}


def soru_mu(metin: str) -> bool:
    if "?" in (metin or ""):
        return True
    t = _tokenlar(metin)
    if any(x in _SORU_KELIMELERI for x in t):
        return True
    return any(re.fullmatch(r"m[iu](yim|ydim|yum|ydum|yiz|ydik|sin|sun|siniz|sunuz)?", x) for x in t)


def tekrar_eden_soru(metin: str, onceki_transkriptler: list[str]) -> bool:
    if not soru_mu(metin):
        return False
    v = embed(metin)
    return any(soru_mu(o) and cosine(v, embed(o)) >= TEKRAR_ESIGI for o in onceki_transkriptler if o)


# ------------------------------------------------------------------ yer beyani
def _kok(token: str) -> str:
    """'parki' -> 'park', 'carsi' -> 'cars' (iyelik/yonelme ekini at, Turkce ek toleransi)."""
    return token[:-1] if len(token) > 3 and token[-1] in "iuae" else token


def yer_beyani(metin: str, bolge_adlari: list[str]) -> str | None:
    """Hasta bir guvenli bolge adinda bulundugunu soylediyse (carsidayim, parktayim) o bolgenin adi."""
    toks = _tokenlar(metin)
    if not any(re.search(r"[dt][ae]y(im|iz)$", t) for t in toks):
        return None
    en_iyi, puan = None, 0
    for ad in bolge_adlari:
        skor = 0
        for k in (_kok(t) for t in _tokenlar(ad) if len(t) >= 2):
            if len(k) <= 3:                         # "ev": yalnizca "evdeyim"
                if k == "ev" and any(re.fullmatch(r"evde(yim|yiz)", t) for t in toks):
                    skor += 2
                continue
            if any(t.startswith(k) for t in toks):
                skor += len(k)
        if skor > puan:
            en_iyi, puan = ad, skor
    return en_iyi


# ------------------------------------------------------------------ ara
def ara_niyeti(metin: str) -> bool:
    if any(x in _ARA_KOKLER for x in _tokenlar(metin)):
        return True
    m = norm(metin)
    return "konusmak istiyorum" in m or "konusabilir miyim" in m or "sesini duymak" in m


def _yakinlik_koku(yakinlik: str) -> str:
    y = norm(yakinlik or "").strip()
    if y and y[-1] in "iuae":                      # oglu -> ogl, kizi -> kiz, torunu -> torun
        y = y[:-1]
    return y


def _ilk_ad(r: dict) -> str:
    return (r["ad"].split() or [""])[0]


def ara_kisisi(metin: str, refakatciler: list[dict], aile: list[dict]) -> dict | None:
    """Aranacak refakatci. Once ad, sonra yakinlik ("oglumla"); eslesme yoksa ilk refakatci."""
    if not refakatciler:
        return None
    toks = _tokenlar(metin)
    for r in refakatciler:
        a = norm(_ilk_ad(r))
        if a and any(t.startswith(a) for t in toks):
            return r
    for k in aile:
        ad_n, kok = norm(k.get("ad", "")), _yakinlik_koku(k.get("yakinlik", ""))
        hedef = (len(ad_n) >= 2 and any(t.startswith(ad_n) for t in toks)) or \
                (len(kok) >= 3 and any(t.startswith(kok) for t in toks))
        if hedef:
            for r in refakatciler:
                if norm(_ilk_ad(r)) == ad_n:
                    return r
    return refakatciler[0]


def ara_eylemi(r: dict) -> dict:
    return {"tip": "ara", "kisi_adi": _ilk_ad(r), "telefon": r.get("telefon")}


def belirtme(ad: str) -> str:
    """Ahmet -> Ahmet'i, Ayşe -> Ayşe'yi."""
    unluler = "aeıioöuü"
    son = next((h for h in reversed(ad.lower()) if h in unluler), "e")
    ek = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[son]
    return f"{ad}'{'y' if ad[-1].lower() in unluler else ''}{ek}"


# ------------------------------------------------------------------ eylem ozeti
_GECMIS_1TEK = re.compile(r"^(\w+[dt](?:ı|i|u|ü))m$", re.I)
_BENIM = {"ben": "o", "bana": "ona", "beni": "onu", "benim": "onun"}


def _kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def eylem_ozeti(metin: str) -> str | None:
    """'caydanligi ocaga koydum' -> 'caydanligi ocaga koydu' (3. sahis). Soru ve ilac beyani degilse."""
    if not metin or soru_mu(metin):
        return None
    for cumle in reversed([c.strip() for c in re.split(r"[.!;\n]+", metin) if c.strip()]):
        sozler = re.findall(r"[\wçğıöşüÇĞİÖŞÜ]+", cumle.replace("'", ""))
        if len(sozler) < 2:
            continue
        m = _GECMIS_1TEK.match(sozler[-1])
        if not m:
            continue
        diger = []
        for s in sozler[:-1]:
            k = _kucuk(s)
            if k in _BENIM:
                diger.append(_BENIM[k])
                continue
            if re.search(r"(ımı|imi|umu|ümü)$", k):          # cayimi -> cayini
                k = k[:-2] + "n" + k[-1]
            diger.append(k)
        if diger and diger[0] == "o":
            diger = diger[1:]
        if not diger:
            continue
        ozet = " ".join(diger + [_kucuk(m.group(1))])
        if "ilac" in norm(ozet):                              # ilac beyani eylem degil
            return None
        return ozet
    return None
