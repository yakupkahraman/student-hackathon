-- Supabase public tablolarinin SQLite aynasi (yalnizca AI'nin kullandiklari).
-- Kaynak: supabase/migrations/20261205150000_sema.sql. Kolon adlari birebir ayni.
-- Tip eslemesi: uuid/enum/time/date/timestamptz -> TEXT (ISO), boolean -> INTEGER (0/1),
-- double precision -> REAL, jsonb -> TEXT (JSON). Yalnizca yerel gelistirme ve testler icindir;
-- Supabase'de bu dosya kullanilmaz. auth.users yok: user_id kolonlari duz TEXT.

CREATE TABLE IF NOT EXISTS profiller (
    user_id TEXT PRIMARY KEY,
    rol TEXT NOT NULL,                      -- hasta | refakatci
    ad TEXT NOT NULL,
    telefon TEXT,
    dil TEXT NOT NULL DEFAULT 'tr',
    ulke TEXT NOT NULL DEFAULT 'TR'
);

CREATE TABLE IF NOT EXISTS hastalar (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL UNIQUE,
    takma_ad TEXT NOT NULL,
    gercek_ad TEXT NOT NULL,
    evre TEXT NOT NULL,                     -- hafif | orta | ileri
    adres_metni TEXT,
    ev_enlem REAL,
    ev_boylam REAL,
    saat_dilimi TEXT NOT NULL DEFAULT 'Europe/Istanbul',
    sessiz_saat_bas TEXT NOT NULL DEFAULT '22:00',
    sessiz_saat_bit TEXT NOT NULL DEFAULT '07:00',
    gun_batimi_bas TEXT NOT NULL DEFAULT '16:00',
    gun_batimi_bit TEXT NOT NULL DEFAULT '20:00',
    profil TEXT NOT NULL DEFAULT '{}',      -- JSON
    uzaklik_esigi_m INTEGER NOT NULL DEFAULT 3000,
    donmeme_esigi_dk INTEGER NOT NULL DEFAULT 90,
    demo_saat_farki TEXT NOT NULL DEFAULT '0'
);

CREATE TABLE IF NOT EXISTS baglantilar (
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    refakatci_id TEXT NOT NULL,
    sira INTEGER NOT NULL CHECK (sira IN (1, 2)),
    hasta_onayi INTEGER NOT NULL DEFAULT 0,
    refakatci_onayi INTEGER NOT NULL DEFAULT 0,
    yasal_temsilci INTEGER NOT NULL DEFAULT 0,
    olusturuldu TEXT,
    PRIMARY KEY (hasta_id, refakatci_id),
    UNIQUE (hasta_id, sira)
);

CREATE TABLE IF NOT EXISTS guvenli_bolgeler (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    ad TEXT NOT NULL,
    enlem REAL NOT NULL,
    boylam REAL NOT NULL,
    yaricap_m INTEGER NOT NULL CHECK (yaricap_m > 0),
    izinli_bas TEXT,
    izinli_bit TEXT
);

CREATE TABLE IF NOT EXISTS konumlar (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    zaman TEXT NOT NULL,
    enlem REAL NOT NULL,
    boylam REAL NOT NULL,
    dogruluk_m REAL,
    bilinen_yer TEXT,
    bolge_ici INTEGER
);

CREATE TABLE IF NOT EXISTS takvim (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    baslik TEXT NOT NULL,
    baslangic TEXT NOT NULL,
    bitis TEXT,
    yer_adi TEXT,
    ekleyen_id TEXT,
    ekleyen_rol TEXT,
    silindi INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ilac_saatleri (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    saat TEXT NOT NULL,                     -- 'HH:MM' (Postgres'te time: 'HH:MM:SS')
    etiket TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ilac_kayitlari (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    ilac_saati_id TEXT NOT NULL REFERENCES ilac_saatleri (id) ON DELETE CASCADE,
    tarih TEXT NOT NULL,
    alindi_zamani TEXT NOT NULL,
    kaynak TEXT NOT NULL,                   -- hasta_beyan | hasta_buton | refakatci
    UNIQUE (ilac_saati_id, tarih)           -- K9 cift doz engeli
);

CREATE TABLE IF NOT EXISTS notlar (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    yazan_id TEXT,
    metin TEXT NOT NULL,
    zaman TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS refakatci_mesajlari (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    yazan_id TEXT,
    metin TEXT,
    ses_yolu TEXT,
    iletim_zamani TEXT,
    durum TEXT NOT NULL DEFAULT 'bekliyor', -- bekliyor | iletildi
    iletildigi_zaman TEXT,
    CHECK (metin IS NOT NULL OR ses_yolu IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS hasta_ciktilari (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    tur TEXT NOT NULL,
    metin TEXT NOT NULL,
    ses_yolu TEXT,
    olusturuldu TEXT NOT NULL,
    okundu_zamani TEXT,
    cevap TEXT
);

CREATE TABLE IF NOT EXISTS kayitlar (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    zaman TEXT NOT NULL,
    transkript TEXT NOT NULL,
    yapilandirilmis TEXT NOT NULL DEFAULT '{}',   -- JSON
    konum_id TEXT
    -- embedding Supabase'de vector(384); aynada yok
);

CREATE TABLE IF NOT EXISTS gunluk_ozetler (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    tarih TEXT NOT NULL,
    ozet TEXT NOT NULL,
    UNIQUE (hasta_id, tarih)
);

CREATE TABLE IF NOT EXISTS raporlar (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    tur TEXT NOT NULL CHECK (tur IN ('aksam', 'haftalik_doktor')),
    aralik_bas TEXT NOT NULL,
    aralik_bit TEXT NOT NULL,
    icerik TEXT NOT NULL,                   -- JSON
    olusturuldu TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS acil_olaylari (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    tetikleyici TEXT NOT NULL CHECK (tetikleyici IN ('buton', 'anahtar_kelime', 'kural', 'ai')),
    adim TEXT NOT NULL,                     -- dogrulama | refakatci_1 | refakatci_2 | hasta_sorusu | arama_ekrani | kapandi
    adim_zamani TEXT NOT NULL,
    kanit TEXT NOT NULL DEFAULT '{}',       -- JSON
    kapanis_nedeni TEXT
);

CREATE TABLE IF NOT EXISTS bildirimler (
    id TEXT PRIMARY KEY,
    hasta_id TEXT NOT NULL REFERENCES hastalar (id) ON DELETE CASCADE,
    seviye TEXT NOT NULL,                   -- sari | turuncu | kirmizi
    kaynak TEXT NOT NULL,                   -- kural | ai
    sinyal TEXT,
    baslik TEXT NOT NULL,
    metin TEXT NOT NULL,
    kanit TEXT NOT NULL DEFAULT '{}',       -- JSON
    olusturuldu TEXT NOT NULL,
    durum TEXT NOT NULL DEFAULT 'yeni',     -- yeni | iletildi | goruldu | ustlenildi | cozuldu
    ustlenen_id TEXT,
    geri_bildirim TEXT,
    acil_olay_id TEXT,
    CHECK (NOT (kaynak = 'ai' AND seviye = 'kirmizi'))
);

CREATE INDEX IF NOT EXISTS idx_konumlar_hasta ON konumlar (hasta_id, zaman);
CREATE INDEX IF NOT EXISTS idx_takvim_hasta ON takvim (hasta_id, baslangic);
CREATE INDEX IF NOT EXISTS idx_ilac_kayit_hasta ON ilac_kayitlari (hasta_id, tarih);
CREATE INDEX IF NOT EXISTS idx_bildirim_hasta ON bildirimler (hasta_id, olusturuldu);
CREATE INDEX IF NOT EXISTS idx_kayit_hasta ON kayitlar (hasta_id, zaman);
CREATE INDEX IF NOT EXISTS idx_mesaj_hasta ON refakatci_mesajlari (hasta_id, durum);
