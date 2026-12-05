"""Demo hastasinin (Ayse Yilmaz) ortak veri satirlari: supabase/seed.sql'deki ile ayni icerik.

SQLite aynasina (ortak_sqlite.sql) yazar; testler ve yerel seed kullanir. Supabase'de seed.sql calisir.
Tekrar cagrilabilir: once bu hastanin satirlarini siler.
"""
import json

from myosa.common import db

HASTA_ID = "00000000-0000-4000-b000-000000000001"
AYSE_USER = "00000000-0000-4000-a000-000000000001"
AHMET_USER = "00000000-0000-4000-a000-000000000002"
ZEYNEP_USER = "00000000-0000-4000-a000-000000000003"
SABAH_ILAC_ID = "00000000-0000-4000-c000-000000000001"
AKSAM_ILAC_ID = "00000000-0000-4000-c000-000000000002"

PROFIL = {
    "yas": 74,
    "meslek": "emekli terzi",
    "aile": [
        {"ad": "Ahmet", "yakinlik": "oğlu", "not": "Her akşam arar."},
        {"ad": "Zeynep", "yakinlik": "kızı", "not": "Pazar günleri ziyarete gelir."},
        {"ad": "Deniz", "yakinlik": "torunu", "not": "8 yaşında."},
    ],
    "vefat_eden_yakinlar": [
        {"ad": "Mehmet", "yakinlik": "eşi",
         "sorulursa": "Mehmet Bey'i çok sevdiğini biliyoruz. Onunla ilgili bir anını anlatmak ister misin?"},
    ],
    "rutin": [
        "Sabah 08:30 kahvaltı, ardından sabah ilacı",
        "Salı ve cumartesi sabahları Beşiktaş çarşısına alışverişe gider",
        "Öğleden sonra Yıldız Parkı'nda kısa yürüyüş",
        "Akşam 21:00 ilacı, 22:30 yatar",
    ],
    "sakinlestirenler": ["Zeki Müren şarkıları", "dikiş makinesinden söz etmek", "torunu Deniz'in fotoğrafları"],
    "tetikleyiciler": ["kalabalık ve gürültü", "acele ettirilmek", "eşinin vefatının hatırlatılması"],
    "telefon_aliskanligi": "Telefonu genelde mutfak tezgâhında bırakır.",
    "riskli_yerler": ["Barbaros Bulvarı karşıya geçiş", "sahil yolu"],
}

_TABLOLAR = ["bildirimler", "acil_olaylari", "raporlar", "gunluk_ozetler", "kayitlar", "hasta_ciktilari",
             "refakatci_mesajlari", "notlar", "ilac_kayitlari", "ilac_saatleri", "takvim", "konumlar",
             "guvenli_bolgeler", "baglantilar"]


def demo_ekle(hasta_id: str = HASTA_ID) -> str:
    """Demo hastayi, refakatcileri, bolgeleri ve ilac saatlerini ekler. hasta_id'yi doner."""
    for t in _TABLOLAR:
        db.execute(f"DELETE FROM {t} WHERE hasta_id=?", (hasta_id,))
    db.execute("DELETE FROM hastalar WHERE id=?", (hasta_id,))
    db.execute("DELETE FROM profiller WHERE user_id IN (?,?,?)", (AYSE_USER, AHMET_USER, ZEYNEP_USER))

    for uid, rol, ad, tel in [(AYSE_USER, "hasta", "Ayşe Yılmaz", "+905550000001"),
                              (AHMET_USER, "refakatci", "Ahmet Yılmaz", "+905550000002"),
                              (ZEYNEP_USER, "refakatci", "Zeynep Yılmaz", "+905550000003")]:
        db.execute("INSERT INTO profiller (user_id, rol, ad, telefon) VALUES (?,?,?,?)", (uid, rol, ad, tel))

    db.insert("hastalar", {
        "id": hasta_id, "user_id": AYSE_USER, "takma_ad": "A. Hanım", "gercek_ad": "Ayşe Yılmaz", "evre": "hafif",
        "adres_metni": "Örnek Sokak No: 5 Daire: 3, Beşiktaş, İstanbul", "ev_enlem": 41.0478, "ev_boylam": 29.0083,
        "profil": json.dumps(PROFIL, ensure_ascii=False)})
    for uid, sira, yasal in [(AHMET_USER, 1, 1), (ZEYNEP_USER, 2, 0)]:
        db.execute("INSERT INTO baglantilar (hasta_id, refakatci_id, sira, hasta_onayi, refakatci_onayi, yasal_temsilci) "
                   "VALUES (?,?,?,1,1,?)", (hasta_id, uid, sira, yasal))
    for ad, enlem, boylam, yaricap, bas, bit in [
            ("Ev", 41.0478, 29.0083, 150, None, None),
            ("Beşiktaş Çarşı", 41.0429, 29.0055, 250, "08:00", "19:00"),
            ("Yıldız Parkı", 41.0494, 29.0127, 300, "09:00", "18:00")]:
        db.insert("guvenli_bolgeler", {"hasta_id": hasta_id, "ad": ad, "enlem": enlem, "boylam": boylam,
                                       "yaricap_m": yaricap, "izinli_bas": bas, "izinli_bit": bit})
    db.insert("ilac_saatleri", {"id": SABAH_ILAC_ID, "hasta_id": hasta_id, "saat": "09:00", "etiket": "sabah ilacı"})
    db.insert("ilac_saatleri", {"id": AKSAM_ILAC_ID, "hasta_id": hasta_id, "saat": "21:00", "etiket": "akşam ilacı"})
    return hasta_id
