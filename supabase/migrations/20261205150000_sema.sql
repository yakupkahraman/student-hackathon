-- Myosa şeması: docs/ARCHITECTURE.md §6 (AI servisiyle ortak sözleşme).
-- FCM kullanılmadığı için push_tokenlari tablosu yok.

create extension if not exists vector with schema extensions;

-- 6.1 Enum'lar --------------------------------------------------------------

create type public.kullanici_rolu as enum ('hasta', 'refakatci');
create type public.evre as enum ('hafif', 'orta', 'ileri');
create type public.uyari_seviyesi as enum ('sari', 'turuncu', 'kirmizi');
create type public.uyari_kaynagi as enum ('kural', 'ai');
create type public.uyari_durumu as enum ('yeni', 'iletildi', 'goruldu', 'ustlenildi', 'cozuldu');
create type public.geri_bildirim as enum ('dogru_uyari', 'normal');
create type public.ilac_kaynagi as enum ('hasta_beyan', 'hasta_buton', 'refakatci');
create type public.cikti_turu as enum ('sohbet_daveti', 'refakatci_mesaji', 'hatirlatma', 'sakinlestirme', 'yol_tarifi', 'iyi_misin');
create type public.mesaj_durumu as enum ('bekliyor', 'iletildi');
create type public.acil_adimi as enum ('dogrulama', 'refakatci_1', 'refakatci_2', 'hasta_sorusu', 'arama_ekrani', 'kapandi');
create type public.riza_turu as enum ('aydinlatma', 'konum', 'transkript', 'takvim', 'refakatci_paylasimi');

-- 6.2 Tablolar --------------------------------------------------------------

create table public.profiller (
  user_id uuid primary key references auth.users (id) on delete cascade,
  rol public.kullanici_rolu not null,
  ad text not null,
  telefon text,
  dil text not null default 'tr',
  ulke text not null default 'TR'
);

create table public.hastalar (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null unique references auth.users (id) on delete cascade,
  takma_ad text not null,
  gercek_ad text not null,
  evre public.evre not null,
  adres_metni text,
  ev_enlem double precision,
  ev_boylam double precision,
  saat_dilimi text not null default 'Europe/Istanbul',
  sessiz_saat_bas time not null default '22:00',
  sessiz_saat_bit time not null default '07:00',
  gun_batimi_bas time not null default '16:00',
  gun_batimi_bit time not null default '20:00',
  profil jsonb not null default '{}'::jsonb,
  uzaklik_esigi_m integer not null default 3000,
  donmeme_esigi_dk integer not null default 90,
  -- Demo panelinin "saati ileri al" özelliği kural motorunda da geçerli olsun diye (§11.2).
  demo_saat_farki interval not null default '0'
);

create table public.baglantilar (
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  refakatci_id uuid not null references auth.users (id) on delete cascade,
  sira smallint not null check (sira in (1, 2)),
  hasta_onayi boolean not null default false,
  refakatci_onayi boolean not null default false,
  yasal_temsilci boolean not null default false,
  olusturuldu timestamptz not null default now(),
  primary key (hasta_id, refakatci_id),
  unique (hasta_id, sira)
);
create index on public.baglantilar (refakatci_id);

create table public.riza_kayitlari (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  tur public.riza_turu not null,
  verildi boolean not null,
  zaman timestamptz not null default now()
);
create index on public.riza_kayitlari (hasta_id);

create table public.guvenli_bolgeler (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  ad text not null,
  enlem double precision not null,
  boylam double precision not null,
  yaricap_m integer not null check (yaricap_m > 0),
  izinli_bas time,
  izinli_bit time
);
create index on public.guvenli_bolgeler (hasta_id);

create table public.konumlar (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  zaman timestamptz not null default now(),
  enlem double precision not null,
  boylam double precision not null,
  dogruluk_m double precision,
  bilinen_yer text,
  bolge_ici boolean
);
create index on public.konumlar (hasta_id, zaman desc);

create table public.cihaz_durumu (
  hasta_id uuid primary key references public.hastalar (id) on delete cascade,
  son_sinyal timestamptz,
  pil smallint check (pil between 0 and 100),
  konum_izni boolean,
  bildirim_izni boolean
);

create table public.takvim (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  baslik text not null,
  baslangic timestamptz not null,
  bitis timestamptz,
  yer_adi text,
  ekleyen_id uuid references auth.users (id) on delete set null,
  ekleyen_rol public.kullanici_rolu,
  silindi boolean not null default false
);
create index on public.takvim (hasta_id, baslangic);

-- İlaç adı ve doz bilerek tutulmaz; yalnızca saat ve etiket.
create table public.ilac_saatleri (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  saat time not null,
  etiket text not null
);
create index on public.ilac_saatleri (hasta_id);

create table public.ilac_kayitlari (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  ilac_saati_id uuid not null references public.ilac_saatleri (id) on delete cascade,
  tarih date not null,
  alindi_zamani timestamptz not null default now(),
  kaynak public.ilac_kaynagi not null,
  -- K9 çift doz engelinin veritabanı güvencesi.
  unique (ilac_saati_id, tarih)
);
create index on public.ilac_kayitlari (hasta_id, tarih);

create table public.notlar (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  yazan_id uuid references auth.users (id) on delete set null,
  metin text not null,
  zaman timestamptz not null default now()
);
create index on public.notlar (hasta_id, zaman desc);

create table public.refakatci_mesajlari (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  yazan_id uuid references auth.users (id) on delete set null,
  metin text,
  ses_yolu text,
  iletim_zamani timestamptz,
  durum public.mesaj_durumu not null default 'bekliyor',
  iletildigi_zaman timestamptz,
  check (metin is not null or ses_yolu is not null)
);
create index on public.refakatci_mesajlari (hasta_id, durum);

create table public.hasta_ciktilari (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  tur public.cikti_turu not null,
  metin text not null,
  ses_yolu text,
  olusturuldu timestamptz not null default now(),
  okundu_zamani timestamptz,
  cevap text
);
create index on public.hasta_ciktilari (hasta_id, olusturuldu desc);

create table public.kayitlar (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  zaman timestamptz not null default now(),
  transkript text not null,
  yapilandirilmis jsonb not null default '{}'::jsonb,
  konum_id uuid references public.konumlar (id) on delete set null,
  embedding extensions.vector(384)
);
create index on public.kayitlar (hasta_id, zaman desc);

create table public.gunluk_ozetler (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  tarih date not null,
  ozet text not null,
  unique (hasta_id, tarih)
);

create table public.raporlar (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  tur text not null check (tur in ('aksam', 'haftalik_doktor')),
  aralik_bas timestamptz not null,
  aralik_bit timestamptz not null,
  icerik jsonb not null,
  olusturuldu timestamptz not null default now()
);
create index on public.raporlar (hasta_id, olusturuldu desc);

create table public.acil_olaylari (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  tetikleyici text not null check (tetikleyici in ('buton', 'anahtar_kelime', 'kural', 'ai')),
  adim public.acil_adimi not null,
  adim_zamani timestamptz not null default now(),
  kanit jsonb not null default '{}'::jsonb,
  kapanis_nedeni text
);
create index on public.acil_olaylari (hasta_id) where adim <> 'kapandi';

create table public.bildirimler (
  id uuid primary key default gen_random_uuid(),
  hasta_id uuid not null references public.hastalar (id) on delete cascade,
  seviye public.uyari_seviyesi not null,
  kaynak public.uyari_kaynagi not null,
  sinyal text,
  baslik text not null,
  metin text not null,
  kanit jsonb not null default '{}'::jsonb,
  olusturuldu timestamptz not null default now(),
  durum public.uyari_durumu not null default 'yeni',
  ustlenen_id uuid references auth.users (id) on delete set null,
  geri_bildirim public.geri_bildirim,
  acil_olay_id uuid references public.acil_olaylari (id) on delete set null,
  -- Kırmızı yalnızca kural motorundan gelir (§7.1).
  constraint ai_kirmizi_yazamaz check (not (kaynak = 'ai' and seviye = 'kirmizi'))
);
create index on public.bildirimler (hasta_id, olusturuldu desc);

create table public.refakatci_tercihleri (
  user_id uuid primary key references auth.users (id) on delete cascade,
  sessiz_bas time,
  sessiz_bit time,
  push_min_seviye public.uyari_seviyesi not null default 'turuncu'
);

-- 6.3 Erişim yardımcıları ----------------------------------------------------
-- security definer: politikaların içinden RLS'e takılmadan bağlantı tablosunu okuyabilmek için.

create function public.hasta_sahibi(p_hasta_id uuid)
returns boolean
language sql stable security definer set search_path = ''
as $$
  select exists (
    select 1 from public.hastalar h
    where h.id = p_hasta_id and h.user_id = (select auth.uid())
  );
$$;

create function public.refakatci_erisebilir(p_hasta_id uuid)
returns boolean
language sql stable security definer set search_path = ''
as $$
  select exists (
    select 1 from public.baglantilar b
    where b.hasta_id = p_hasta_id
      and b.refakatci_id = (select auth.uid())
      and b.hasta_onayi and b.refakatci_onayi
  );
$$;

create function public.erisebilir(p_hasta_id uuid)
returns boolean
language sql stable security definer set search_path = ''
as $$
  select public.hasta_sahibi(p_hasta_id) or public.refakatci_erisebilir(p_hasta_id);
$$;

revoke execute on function public.hasta_sahibi(uuid), public.refakatci_erisebilir(uuid), public.erisebilir(uuid) from public, anon;
grant execute on function public.hasta_sahibi(uuid), public.refakatci_erisebilir(uuid), public.erisebilir(uuid) to authenticated;

-- 6.3 RLS -------------------------------------------------------------------
-- AI servisi service_role kullanır ve RLS'e tabi değildir.
-- Durum değiştiren işlemler (ilaç, acil, üstlenme, heartbeat) RPC'lerle yapılır; tablolara doğrudan yazılmaz.

alter table public.profiller enable row level security;
alter table public.hastalar enable row level security;
alter table public.baglantilar enable row level security;
alter table public.riza_kayitlari enable row level security;
alter table public.guvenli_bolgeler enable row level security;
alter table public.konumlar enable row level security;
alter table public.cihaz_durumu enable row level security;
alter table public.takvim enable row level security;
alter table public.ilac_saatleri enable row level security;
alter table public.ilac_kayitlari enable row level security;
alter table public.notlar enable row level security;
alter table public.refakatci_mesajlari enable row level security;
alter table public.hasta_ciktilari enable row level security;
alter table public.kayitlar enable row level security;
alter table public.gunluk_ozetler enable row level security;
alter table public.raporlar enable row level security;
alter table public.acil_olaylari enable row level security;
alter table public.bildirimler enable row level security;
alter table public.refakatci_tercihleri enable row level security;

-- profiller: kendi profili ve bağlı olduğu kişilerin profilleri ("Ahmet'i ara" için telefon gerekir).
create policy profil_oku on public.profiller for select to authenticated
using (
  user_id = (select auth.uid())
  or exists (
    select 1 from public.baglantilar b
    join public.hastalar h on h.id = b.hasta_id
    where public.erisebilir(b.hasta_id)
      and (h.user_id = profiller.user_id or b.refakatci_id = profiller.user_id)
  )
);
create policy profil_ekle on public.profiller for insert to authenticated
with check (user_id = (select auth.uid()));
create policy profil_guncelle on public.profiller for update to authenticated
using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

-- hastalar: ayarları yalnızca refakatçi değiştirir.
create policy hasta_oku on public.hastalar for select to authenticated
using (public.erisebilir(id));
create policy hasta_guncelle on public.hastalar for update to authenticated
using (public.refakatci_erisebilir(id)) with check (public.refakatci_erisebilir(id));

create policy baglanti_oku on public.baglantilar for select to authenticated
using (refakatci_id = (select auth.uid()) or public.hasta_sahibi(hasta_id));

create policy riza_oku on public.riza_kayitlari for select to authenticated
using (public.erisebilir(hasta_id));
create policy riza_ekle on public.riza_kayitlari for insert to authenticated
with check (user_id = (select auth.uid()) and public.erisebilir(hasta_id));

create policy bolge_oku on public.guvenli_bolgeler for select to authenticated
using (public.erisebilir(hasta_id));
create policy bolge_yaz on public.guvenli_bolgeler for all to authenticated
using (public.refakatci_erisebilir(hasta_id)) with check (public.refakatci_erisebilir(hasta_id));

-- konumlar: hasta cihazı yazar; demo panelindeki konum simülasyonu için refakatçi de yazabilir.
create policy konum_oku on public.konumlar for select to authenticated
using (public.erisebilir(hasta_id));
create policy konum_ekle on public.konumlar for insert to authenticated
with check (public.erisebilir(hasta_id));

create policy cihaz_oku on public.cihaz_durumu for select to authenticated
using (public.erisebilir(hasta_id));

create policy takvim_oku on public.takvim for select to authenticated
using (public.erisebilir(hasta_id));
create policy takvim_ekle on public.takvim for insert to authenticated
with check (public.erisebilir(hasta_id) and ekleyen_id = (select auth.uid()));
create policy takvim_guncelle on public.takvim for update to authenticated
using (public.erisebilir(hasta_id)) with check (public.erisebilir(hasta_id));

create policy ilac_saati_oku on public.ilac_saatleri for select to authenticated
using (public.erisebilir(hasta_id));
create policy ilac_saati_yaz on public.ilac_saatleri for all to authenticated
using (public.refakatci_erisebilir(hasta_id)) with check (public.refakatci_erisebilir(hasta_id));

create policy ilac_kaydi_oku on public.ilac_kayitlari for select to authenticated
using (public.erisebilir(hasta_id));

create policy not_oku on public.notlar for select to authenticated
using (public.erisebilir(hasta_id));
create policy not_ekle on public.notlar for insert to authenticated
with check (public.refakatci_erisebilir(hasta_id) and yazan_id = (select auth.uid()));

create policy mesaj_oku on public.refakatci_mesajlari for select to authenticated
using (public.erisebilir(hasta_id));
create policy mesaj_ekle on public.refakatci_mesajlari for insert to authenticated
with check (public.refakatci_erisebilir(hasta_id) and yazan_id = (select auth.uid()));

-- hasta_ciktilari: hasta okundu bilgisini ve cevabını yazar.
create policy cikti_oku on public.hasta_ciktilari for select to authenticated
using (public.erisebilir(hasta_id));
create policy cikti_guncelle on public.hasta_ciktilari for update to authenticated
using (public.hasta_sahibi(hasta_id)) with check (public.hasta_sahibi(hasta_id));

create policy kayit_oku on public.kayitlar for select to authenticated
using (public.erisebilir(hasta_id));
create policy ozet_oku on public.gunluk_ozetler for select to authenticated
using (public.erisebilir(hasta_id));
create policy rapor_oku on public.raporlar for select to authenticated
using (public.erisebilir(hasta_id));
create policy acil_oku on public.acil_olaylari for select to authenticated
using (public.erisebilir(hasta_id));
create policy bildirim_oku on public.bildirimler for select to authenticated
using (public.erisebilir(hasta_id));

create policy tercih_kendi on public.refakatci_tercihleri for all to authenticated
using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

-- Realtime ------------------------------------------------------------------

alter publication supabase_realtime add table
  public.bildirimler,
  public.hasta_ciktilari,
  public.konumlar,
  public.kayitlar,
  public.refakatci_mesajlari,
  public.acil_olaylari,
  public.cihaz_durumu;
