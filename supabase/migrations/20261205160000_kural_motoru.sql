-- Kural motoru, acil durum zinciri, RPC'ler ve demo araçları (docs/ARCHITECTURE.md §6.4, §7, §8, §11.2).
-- Zaman: kurallar hastanın "simüle" saatine göre çalışır (now() + hastalar.demo_saat_farki),
-- böylece demo panelinden saat ileri alınınca K5/K10/K11/K15 da tetiklenir.
-- AI servisi: private.ayarlar'da ai_base_url varsa olaylar /events'e gider; yoksa deterministik yedekler çalışır.

create extension if not exists pg_cron;
create extension if not exists pg_net with schema extensions;

create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create table private.ayarlar (
  anahtar text primary key,
  deger text not null
);

alter publication supabase_realtime add table public.hastalar;

-- Yardımcılar ---------------------------------------------------------------

create function private.ayar(p_anahtar text) returns text
language sql stable set search_path = '' as $$
  select deger from private.ayarlar where anahtar = p_anahtar;
$$;

create function private.ai_aktif() returns boolean
language sql stable set search_path = '' as $$
  select coalesce(private.ayar('ai_base_url'), '') <> '';
$$;

create function private.hasta_simdi(p_hasta uuid) returns timestamptz
language sql stable set search_path = '' as $$
  select now() + coalesce((select demo_saat_farki from public.hastalar where id = p_hasta), interval '0');
$$;

create function private.yerel(p_hasta uuid) returns timestamp
language sql stable set search_path = '' as $$
  select private.hasta_simdi(h.id) at time zone h.saat_dilimi from public.hastalar h where h.id = p_hasta;
$$;

-- Gece yarısını aşan aralıklar (22:00–07:00) için.
create function private.aralikta(p_saat time, p_bas time, p_bit time) returns boolean
language sql immutable set search_path = '' as $$
  select case
    when p_bas is null or p_bit is null then true
    when p_bas <= p_bit then p_saat >= p_bas and p_saat < p_bit
    else p_saat >= p_bas or p_saat < p_bit
  end;
$$;

create function private.mesafe_m(lat1 float8, lon1 float8, lat2 float8, lon2 float8) returns float8
language sql immutable set search_path = '' as $$
  select 2 * 6371000 * asin(sqrt(
    power(sin(radians(lat2 - lat1) / 2), 2)
    + cos(radians(lat1)) * cos(radians(lat2)) * power(sin(radians(lon2 - lon1) / 2), 2)
  ));
$$;

create function private.ad(p_hasta uuid) returns text
language sql stable set search_path = '' as $$
  select split_part(gercek_ad, ' ', 1) from public.hastalar where id = p_hasta;
$$;

create function private.refakatci_adi(p_hasta uuid, p_sira int) returns text
language sql stable set search_path = '' as $$
  select split_part(p.ad, ' ', 1)
  from public.baglantilar b join public.profiller p on p.user_id = b.refakatci_id
  where b.hasta_id = p_hasta and b.sira = p_sira;
$$;

create function private.ai_olay(p_hasta uuid, p_tip text, p_veri jsonb) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not private.ai_aktif() then
    return;
  end if;
  perform net.http_post(
    url := private.ayar('ai_base_url') || '/events',
    body := jsonb_build_object(
      'tip', p_tip, 'hasta_id', p_hasta, 'zaman', private.hasta_simdi(p_hasta), 'veri', p_veri
    ),
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'X-Myosa-Secret', coalesce(private.ayar('ai_shared_secret'), '')
    )
  );
end;
$$;

create function private.bildirim(
  p_hasta uuid, p_seviye public.uyari_seviyesi, p_sinyal text, p_baslik text, p_metin text,
  p_kanit jsonb default '{}', p_acil uuid default null
) returns uuid
language sql security definer set search_path = '' as $$
  insert into public.bildirimler (hasta_id, seviye, kaynak, sinyal, baslik, metin, kanit, acil_olay_id)
  values (p_hasta, p_seviye, 'kural', p_sinyal, p_baslik, p_metin, coalesce(p_kanit, '{}'), p_acil)
  returning id;
$$;

-- Aynı sinyal için tekrar bildirim üretmemek için (kanit alt kümesiyle eşleşir).
create function private.bildirim_var(p_hasta uuid, p_sinyal text, p_kanit jsonb) returns boolean
language sql stable set search_path = '' as $$
  select exists (
    select 1 from public.bildirimler
    where hasta_id = p_hasta and sinyal = p_sinyal and kanit @> p_kanit
  );
$$;

create function private.cikti(p_hasta uuid, p_tur public.cikti_turu, p_metin text) returns uuid
language sql security definer set search_path = '' as $$
  insert into public.hasta_ciktilari (hasta_id, tur, metin) values (p_hasta, p_tur, p_metin) returning id;
$$;

create function private.cagiran_hasta() returns uuid
language sql stable security definer set search_path = '' as $$
  select id from public.hastalar where user_id = (select auth.uid());
$$;

create function private.refakatci_yetkisi(p_hasta uuid) returns void
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.refakatci_erisebilir(p_hasta) then
    raise exception 'Bu hasta için yetkiniz yok.' using errcode = '42501';
  end if;
end;
$$;

-- Acil durum zinciri (§7.2) ---------------------------------------------------

create function private.aktif_acil(p_hasta uuid) returns uuid
language sql stable set search_path = '' as $$
  select id from public.acil_olaylari
  where hasta_id = p_hasta and adim <> 'kapandi'
  order by adim_zamani desc limit 1;
$$;

create function private.acil_aciklama(o public.acil_olaylari) returns text
language sql stable set search_path = '' as $$
  select case o.tetikleyici
    when 'buton' then 'ACİL düğmesine basıldı.'
    when 'anahtar_kelime' then 'Konuşmada acil ifade: "' || coalesce(o.kanit ->> 'metin', '') || '"'
    when 'ai' then coalesce(o.kanit ->> 'aciklama', 'Myosa konuşmada acil bir durum fark etti.')
    else case o.kanit ->> 'sinyal'
      when 'gece_bolge_disi' then 'Gece saatlerinde güvenli bölge dışında.'
      when 'uzaklik' then 'Evden ' || round(((o.kanit ->> 'mesafe_m')::numeric) / 1000, 1) || ' km uzakta.'
      when 'donmeme' then (o.kanit ->> 'dakika') || ' dakikadır güvenli bölge dışında.'
      else 'Kural motoru acil durum başlattı.'
    end
  end;
$$;

create function private.acil_adima_gec(p_olay uuid, p_adim public.acil_adimi, p_neden text default null)
returns void
language plpgsql security definer set search_path = '' as $$
declare
  o public.acil_olaylari;
  v_ad text;
  v_r1 text;
  v_r2 text;
begin
  update public.acil_olaylari
  set adim = p_adim, adim_zamani = now(), kapanis_nedeni = coalesce(p_neden, kapanis_nedeni)
  where id = p_olay and adim <> 'kapandi'
  returning * into o;
  if o.id is null then
    return;
  end if;

  v_ad := private.ad(o.hasta_id);
  v_r1 := coalesce(private.refakatci_adi(o.hasta_id, 1), 'Yakının');
  v_r2 := private.refakatci_adi(o.hasta_id, 2);

  case p_adim
    when 'dogrulama' then
      perform private.cikti(o.hasta_id, 'iyi_misin', 'İyi misin? İyiysen "İyiyim" düğmesine bas.');
      perform private.bildirim(o.hasta_id, 'turuncu', 'acil_dogrulama', v_ad || ' kontrol ediliyor',
        private.acil_aciklama(o) || ' "İyi misin?" diye soruldu; 60 saniye içinde cevap gelmezse acil durum başlayacak.',
        o.kanit, o.id);
    when 'refakatci_1' then
      perform private.bildirim(o.hasta_id, 'kirmizi', 'acil', 'Acil durum: ' || v_ad,
        private.acil_aciklama(o), o.kanit || jsonb_build_object('hedef_sira', 1), o.id);
      perform private.cikti(o.hasta_id, 'sakinlestirme', v_r1 || ' haberdar edildi. Yardım geliyor, ben de buradayım.');
    when 'refakatci_2' then
      perform private.bildirim(o.hasta_id, 'kirmizi', 'acil', 'Acil durum sürüyor: ' || v_ad,
        v_r1 || ' 5 dakikadır üstlenmedi. ' || private.acil_aciklama(o),
        o.kanit || jsonb_build_object('hedef_sira', 2), o.id);
      if v_r2 is not null then
        perform private.cikti(o.hasta_id, 'sakinlestirme', v_r2 || ' da haberdar edildi. Sakin ol, yalnız değilsin.');
      end if;
    when 'hasta_sorusu' then
      perform private.bildirim(o.hasta_id, 'kirmizi', 'acil', 'Kimse üstlenmedi: ' || v_ad,
        v_ad || ' için acil yardım aranıp aranmayacağı soruluyor.', o.kanit, o.id);
    when 'arama_ekrani' then
      perform private.bildirim(o.hasta_id, 'kirmizi', 'acil', 'Acil arama ekranı açıldı: ' || v_ad,
        v_ad || ' acil yardımı aramak istedi; telefonunda arama ekranı açık.', o.kanit, o.id);
    when 'kapandi' then
      update public.bildirimler set durum = 'cozuldu'
      where acil_olay_id = o.id and durum not in ('ustlenildi', 'cozuldu');
      if p_neden = 'hasta_iyi' then
        perform private.bildirim(o.hasta_id, 'sari', 'acil_kapandi', v_ad || ' iyi olduğunu söyledi',
          private.acil_aciklama(o) || ' "İyiyim" cevabı geldi.', o.kanit, o.id);
      end if;
  end case;
end;
$$;

-- K3/K4/K5: çıkarıma dayalı acil durumlar 60 sn doğrulamayla başlar.
create function private.acil_kural(p_hasta uuid, p_sinyal text, p_kanit jsonb) returns void
language plpgsql security definer set search_path = '' as $$
declare
  o uuid;
begin
  if private.aktif_acil(p_hasta) is not null then
    return;
  end if;
  -- "İyiyim" dendikten hemen sonra bir sonraki konum güncellemesi aynı alarmı yeniden açmasın.
  if exists (
    select 1 from public.acil_olaylari
    where hasta_id = p_hasta and kanit ->> 'sinyal' = p_sinyal and adim_zamani > now() - interval '30 minutes'
  ) then
    return;
  end if;
  insert into public.acil_olaylari (hasta_id, tetikleyici, adim, kanit)
  values (p_hasta, 'kural', 'dogrulama', p_kanit || jsonb_build_object('sinyal', p_sinyal))
  returning id into o;
  perform private.acil_adima_gec(o, 'dogrulama');
end;
$$;

create function private.acil_zinciri_ilerlet() returns void
language plpgsql security definer set search_path = '' as $$
declare
  o public.acil_olaylari;
begin
  for o in select * from public.acil_olaylari where adim in ('dogrulama', 'refakatci_1', 'refakatci_2') loop
    if o.adim = 'dogrulama' and now() - o.adim_zamani >= interval '60 seconds' then
      perform private.acil_adima_gec(o.id, 'refakatci_1');
    elsif o.adim = 'refakatci_1' and now() - o.adim_zamani >= interval '5 minutes' then
      perform private.acil_adima_gec(o.id,
        case when private.refakatci_adi(o.hasta_id, 2) is null then 'hasta_sorusu' else 'refakatci_2' end::public.acil_adimi);
    elsif o.adim = 'refakatci_2' and now() - o.adim_zamani >= interval '5 minutes' then
      perform private.acil_adima_gec(o.id, 'hasta_sorusu');
    end if;
  end loop;
end;
$$;

-- Konum kuralları (K3, K4, K6, K7) ---------------------------------------------

create function private.konum_hazirla() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  yerel_saat time;
  yer text;
begin
  new.zaman := private.hasta_simdi(new.hasta_id);
  yerel_saat := private.yerel(new.hasta_id)::time;
  select g.ad into yer
  from public.guvenli_bolgeler g
  where g.hasta_id = new.hasta_id
    and private.mesafe_m(new.enlem, new.boylam, g.enlem, g.boylam) <= g.yaricap_m
    and private.aralikta(yerel_saat, g.izinli_bas, g.izinli_bit)
  order by private.mesafe_m(new.enlem, new.boylam, g.enlem, g.boylam)
  limit 1;
  new.bolge_ici := yer is not null;
  new.bilinen_yer := yer;
  return new;
end;
$$;

create function private.konum_kurallari() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  h public.hastalar;
  onceki public.konumlar;
  uzaklik float8;
  plan public.takvim;
  v_ad text;
begin
  select * into h from public.hastalar where id = new.hasta_id;
  select * into onceki from public.konumlar
  where hasta_id = new.hasta_id and id <> new.id and zaman <= new.zaman
  order by zaman desc limit 1;
  v_ad := private.ad(h.id);

  if h.ev_enlem is not null then
    uzaklik := private.mesafe_m(new.enlem, new.boylam, h.ev_enlem, h.ev_boylam);
    if uzaklik > h.uzaklik_esigi_m then
      perform private.acil_kural(h.id, 'uzaklik', jsonb_build_object('konum_id', new.id, 'mesafe_m', round(uzaklik)));
      return null;
    end if;
  end if;

  if not new.bolge_ici then
    if private.aralikta((new.zaman at time zone h.saat_dilimi)::time, h.sessiz_saat_bas, h.sessiz_saat_bit) then
      perform private.acil_kural(h.id, 'gece_bolge_disi', jsonb_build_object('konum_id', new.id));
      return null;
    end if;

    -- K6/K7 yalnızca bölgeden çıkış anında değerlendirilir.
    if coalesce(onceki.bolge_ici, true) then
      select * into plan from public.takvim t
      where t.hasta_id = h.id and not t.silindi
        and new.zaman between t.baslangic - interval '30 minutes'
                          and coalesce(t.bitis, t.baslangic + interval '2 hours') + interval '30 minutes'
      order by t.baslangic limit 1;

      if plan.id is not null then
        perform private.bildirim(h.id, 'sari', 'planli_cikis', 'Planlı çıkış: ' || plan.baslik,
          v_ad || ' evden çıktı. Takvimde bu saatte "' || plan.baslik || '" var.',
          jsonb_build_object('konum_id', new.id, 'takvim_id', plan.id));
        perform private.cikti(h.id, 'hatirlatma',
          'İyi gezmeler! ' || plan.baslik || ' için çıktın. İşin bitince eve dönmeyi unutma.');
      else
        perform private.bildirim(h.id, 'sari', 'plansiz_cikis', 'Plansız çıkış',
          v_ad || ' güvenli bölge dışına çıktı; takvimde bu saate plan yok.',
          jsonb_build_object('konum_id', new.id));
        perform private.ai_olay(h.id, 'kural_sinyali',
          jsonb_build_object('sinyal', 'plansiz_cikis', 'kanit', jsonb_build_object('konum_id', new.id)));
      end if;
    end if;
  elsif onceki.id is not null and not onceki.bolge_ici then
    perform private.bildirim(h.id, 'sari', 'bolgeye_donus', v_ad || ' güvenli bölgede',
      v_ad || ' ' || coalesce(new.bilinen_yer, 'güvenli bölge') || ' konumuna döndü.',
      jsonb_build_object('konum_id', new.id));
  end if;
  return null;
end;
$$;

create trigger konum_hazirla before insert on public.konumlar
for each row execute function private.konum_hazirla();
create trigger konum_kurallari after insert on public.konumlar
for each row execute function private.konum_kurallari();

-- K8: beyan ↔ konum ------------------------------------------------------------

create function private.kayit_kurallari() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  beyan text := new.yapilandirilmis ->> 'yer_beyani';
  bolge public.guvenli_bolgeler;
  son public.konumlar;
begin
  if beyan is null then
    return null;
  end if;
  select * into bolge from public.guvenli_bolgeler where hasta_id = new.hasta_id and ad ilike beyan limit 1;
  select * into son from public.konumlar where hasta_id = new.hasta_id order by zaman desc limit 1;
  if bolge.id is null or son.id is null then
    return null;
  end if;
  if private.mesafe_m(son.enlem, son.boylam, bolge.enlem, bolge.boylam) > bolge.yaricap_m then
    if private.ai_aktif() then
      perform private.ai_olay(new.hasta_id, 'kural_sinyali', jsonb_build_object(
        'sinyal', 'beyan_konum_uyusmazligi',
        'kanit', jsonb_build_object('konum_id', son.id, 'kayit_id', new.id)));
    else
      perform private.bildirim(new.hasta_id, 'sari', 'beyan_konum_uyusmazligi', 'Söylenen yer ile konum farklı',
        private.ad(new.hasta_id) || ' "' || beyan || '" olduğunu söyledi ama konumu ' ||
        coalesce(son.bilinen_yer, 'başka bir yerde') || ' görünüyor.',
        jsonb_build_object('konum_id', son.id, 'kayit_id', new.id));
    end if;
  end if;
  return null;
end;
$$;

create trigger kayit_kurallari after insert on public.kayitlar
for each row execute function private.kayit_kurallari();

-- K12: düşük pil ----------------------------------------------------------------

create function private.cihaz_kurallari() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  v_tarih date := private.yerel(new.hasta_id)::date;
begin
  if new.pil is not null and new.pil < 20
     and not private.bildirim_var(new.hasta_id, 'dusuk_pil', jsonb_build_object('tarih', v_tarih)) then
    perform private.bildirim(new.hasta_id, 'sari', 'dusuk_pil', 'Telefonun pili azaldı',
      private.ad(new.hasta_id) || ' telefonunun pili %' || new.pil || '.', jsonb_build_object('tarih', v_tarih, 'pil', new.pil));
  end if;
  return null;
end;
$$;

create trigger cihaz_kurallari after insert or update of pil on public.cihaz_durumu
for each row execute function private.cihaz_kurallari();

-- K14: AI bildirim sınırı ----------------------------------------------------------

create function private.bildirim_siniri() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.kaynak = 'ai' and new.seviye = 'turuncu' and (
    select count(*) from public.bildirimler
    where hasta_id = new.hasta_id and kaynak = 'ai' and seviye = 'turuncu'
      and olusturuldu > now() - interval '1 hour'
  ) >= 3 then
    new.seviye := 'sari';
    new.kanit := new.kanit || jsonb_build_object('seviye_dusuruldu', 'turuncu');
  end if;
  return new;
end;
$$;

create trigger bildirim_siniri before insert on public.bildirimler
for each row execute function private.bildirim_siniri();

-- Refakatçi veri değiştirdiğinde AI'ye haber (§5.2 veri_degisti) --------------------

create function private.veri_degisti() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  perform private.ai_olay(new.hasta_id, 'veri_degisti',
    jsonb_build_object('tablo', tg_table_name, 'kayit_id', new.id));
  return null;
end;
$$;

create trigger veri_degisti after insert on public.notlar
for each row execute function private.veri_degisti();
create trigger veri_degisti after insert on public.takvim
for each row execute function private.veri_degisti();
create trigger veri_degisti after insert on public.refakatci_mesajlari
for each row execute function private.veri_degisti();

-- Akşam raporu (AI yokken deterministik yedek) ---------------------------------------

create function private.aksam_raporu(p_hasta uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  h public.hastalar;
  v_tarih date := private.yerel(p_hasta)::date;
  v_bas timestamptz;
  v_bit timestamptz;
  ilaclar jsonb;
  konum jsonb;
  uyarilar jsonb;
  konusma int;
  tekrar int;
  alinmayan int;
  ozet text;
  rapor uuid;
begin
  select * into h from public.hastalar where id = p_hasta;
  v_bas := v_tarih::timestamp at time zone h.saat_dilimi;
  v_bit := v_bas + interval '1 day';

  select coalesce(jsonb_agg(jsonb_build_object(
      'etiket', s.etiket, 'saat', to_char(s.saat, 'HH24:MI'),
      'alindi', k.id is not null, 'zaman', k.alindi_zamani, 'kaynak', k.kaynak
    ) order by s.saat), '[]'),
    count(*) filter (where k.id is null)
  into ilaclar, alinmayan
  from public.ilac_saatleri s
  left join public.ilac_kayitlari k on k.ilac_saati_id = s.id and k.tarih = v_tarih
  where s.hasta_id = p_hasta;

  select jsonb_build_object(
    'olcum', count(*),
    'bolge_disi', count(*) filter (where not bolge_ici),
    'en_uzak_m', round(max(private.mesafe_m(enlem, boylam, h.ev_enlem, h.ev_boylam)))
  ) into konum
  from public.konumlar where hasta_id = p_hasta and zaman >= v_bas and zaman < v_bit;

  select jsonb_build_object(
    'sari', count(*) filter (where seviye = 'sari'),
    'turuncu', count(*) filter (where seviye = 'turuncu'),
    'kirmizi', count(*) filter (where seviye = 'kirmizi')
  ) into uyarilar
  from public.bildirimler where hasta_id = p_hasta and olusturuldu >= v_bas - h.demo_saat_farki and olusturuldu < v_bit - h.demo_saat_farki;

  select count(*), count(*) filter (where (yapilandirilmis ->> 'tekrar_eden_soru')::boolean)
  into konusma, tekrar
  from public.kayitlar where hasta_id = p_hasta and zaman >= v_bas - h.demo_saat_farki and zaman < v_bit - h.demo_saat_farki;

  ozet := private.ad(p_hasta) || ' bugün ' || konusma || ' kez konuştu'
    || case when tekrar > 0 then ', ' || tekrar || ' soruyu tekrar sordu' else '' end
    || '. ' || case when alinmayan = 0 then 'Tüm ilaçlar teyit edildi.' else alinmayan || ' ilaç teyit edilmedi.' end
    || case when (konum ->> 'bolge_disi')::int > 0 then ' Gün içinde güvenli bölge dışında görüldü.' else ' Gün boyu güvenli bölgelerdeydi.' end;

  insert into public.raporlar (hasta_id, tur, aralik_bas, aralik_bit, icerik)
  values (p_hasta, 'aksam', v_bas, v_bit, jsonb_build_object(
    'kaynak', 'kural', 'tarih', v_tarih, 'ozet', ozet, 'ilaclar', ilaclar, 'konum', konum,
    'uyarilar', uyarilar, 'konusma_sayisi', konusma, 'tekrar_eden_soru', tekrar,
    'oneriler', jsonb_build_array('Gözlemler tıbbi değerlendirme değildir; değişiklik fark ederseniz doktorunuza danışın.')
  ))
  returning id into rapor;

  insert into public.gunluk_ozetler (hasta_id, tarih, ozet) values (p_hasta, v_tarih, ozet)
  on conflict (hasta_id, tarih) do update set ozet = excluded.ozet;
  return rapor;
end;
$$;

-- Zamanlayıcı kuralları (K5, K10, K11, K13, K15, mesaj teslimi, akşam raporu) -----------

create function private.kural_tara(p_hasta uuid default null) returns void
language plpgsql security definer set search_path = '' as $$
declare
  h public.hastalar;
  simdi timestamptz;
  yerel timestamp;
  v_ad text;
  son public.konumlar;
  cikis timestamptz;
  s public.ilac_saatleri;
  cihaz public.cihaz_durumu;
  davet_ids uuid[];
  davet_cevapsiz boolean;
  davet_en_eski timestamptz;
  m public.refakatci_mesajlari;
  yazan text;
begin
  for h in select * from public.hastalar where p_hasta is null or id = p_hasta loop
    simdi := private.hasta_simdi(h.id);
    yerel := simdi at time zone h.saat_dilimi;
    v_ad := private.ad(h.id);

    -- K5: uzun süre dönmeme
    select * into son from public.konumlar where hasta_id = h.id order by zaman desc limit 1;
    if son.id is not null and not son.bolge_ici then
      select min(k.zaman) into cikis from public.konumlar k
      where k.hasta_id = h.id and not k.bolge_ici
        and k.zaman > coalesce((select max(zaman) from public.konumlar where hasta_id = h.id and bolge_ici), '-infinity');
      if simdi - cikis > make_interval(mins => h.donmeme_esigi_dk) then
        perform private.acil_kural(h.id, 'donmeme', jsonb_build_object(
          'konum_id', son.id, 'dakika', floor(extract(epoch from simdi - cikis) / 60)));
      end if;
    end if;

    -- K10: ilaç teyidi yok
    for s in select * from public.ilac_saatleri where hasta_id = h.id loop
      if yerel::time > s.saat + interval '30 minutes' and yerel::time - s.saat < interval '12 hours'
         and not exists (select 1 from public.ilac_kayitlari where ilac_saati_id = s.id and tarih = yerel::date)
         and not private.bildirim_var(h.id, 'ilac_teyidi_yok', jsonb_build_object('ilac_saati_id', s.id, 'tarih', yerel::date)) then
        perform private.bildirim(h.id, 'sari', 'ilac_teyidi_yok', s.etiket || ' teyit edilmedi',
          v_ad || ' için ' || to_char(s.saat, 'HH24:MI') || ' ' || s.etiket || ' teyidi 30 dakikadır gelmedi.',
          jsonb_build_object('ilac_saati_id', s.id, 'tarih', yerel::date));
      end if;
    end loop;

    -- K11: telefon sessiz
    select * into cihaz from public.cihaz_durumu where hasta_id = h.id;
    if cihaz.son_sinyal is not null and simdi - cihaz.son_sinyal > interval '30 minutes'
       and not private.bildirim_var(h.id, 'telefon_sessiz', jsonb_build_object('son_sinyal', cihaz.son_sinyal)) then
      perform private.bildirim(h.id, 'sari', 'telefon_sessiz', 'Telefondan sinyal yok',
        v_ad || ' telefonundan ' || floor(extract(epoch from simdi - cihaz.son_sinyal) / 60) || ' dakikadır sinyal gelmiyor.',
        jsonb_build_object('son_sinyal', cihaz.son_sinyal));
    end if;

    -- K13: art arda iki cevapsız sohbet daveti
    select array_agg(c.id order by c.olusturuldu desc),
           bool_and(c.cevap is null and c.okundu_zamani is null),
           min(c.olusturuldu)
    into davet_ids, davet_cevapsiz, davet_en_eski
    from (select * from public.hasta_ciktilari where hasta_id = h.id and tur = 'sohbet_daveti'
          order by olusturuldu desc limit 2) c;
    if cardinality(davet_ids) = 2 and davet_cevapsiz and now() - davet_en_eski > interval '10 minutes'
       and not private.bildirim_var(h.id, 'kacirilan_davet', jsonb_build_object('cikti_id', davet_ids[1])) then
      perform private.bildirim(h.id, 'sari', 'kacirilan_davet', 'Sohbet davetleri cevapsız',
        v_ad || ' son iki sohbet davetine cevap vermedi.', jsonb_build_object('cikti_id', davet_ids[1]));
      perform private.ai_olay(h.id, 'kural_sinyali',
        jsonb_build_object('sinyal', 'kacirilan_davet', 'kanit', jsonb_build_object('cikti_id', davet_ids[1])));
    end if;

    -- K15: gün batımı hazırlığı
    if yerel::time between h.gun_batimi_bas - interval '30 minutes' and h.gun_batimi_bas
       and not private.bildirim_var(h.id, 'gun_batimi', jsonb_build_object('tarih', yerel::date)) then
      perform private.bildirim(h.id, 'sari', 'gun_batimi', 'Akşam saatleri yaklaşıyor',
        to_char(h.gun_batimi_bas, 'HH24:MI') || ' sonrası huzursuzluk artabilir. '
          || coalesce('Sakinleştiren: ' || (h.profil -> 'sakinlestirenler' ->> 0) || '.', ''),
        jsonb_build_object('tarih', yerel::date));
    end if;

    -- Refakatçi mesajı teslimi: AI varsa o iletir (kendi sözcükleriyle), yoksa olduğu gibi iletilir.
    if not private.ai_aktif() then
      for m in select * from public.refakatci_mesajlari
               where hasta_id = h.id and durum = 'bekliyor' and coalesce(iletim_zamani, '-infinity') <= simdi
               and metin is not null loop
        select split_part(ad, ' ', 1) into yazan from public.profiller where user_id = m.yazan_id;
        perform private.cikti(h.id, 'refakatci_mesaji', coalesce(yazan, 'Yakının') || ' sana bir mesaj bıraktı: ' || m.metin);
        update public.refakatci_mesajlari set durum = 'iletildi', iletildigi_zaman = simdi where id = m.id;
      end loop;
    end if;

    -- Akşam raporu: hastanın saatiyle 20:30'dan sonra günde bir kez.
    if yerel::time >= time '20:30' and not exists (
      select 1 from public.raporlar where hasta_id = h.id and tur = 'aksam' and icerik ->> 'tarih' = (yerel::date)::text
    ) then
      if private.ai_aktif() then
        perform private.ai_olay(h.id, 'zamanlayici', jsonb_build_object('is', 'aksam_raporu'));
      else
        perform private.aksam_raporu(h.id);
      end if;
    end if;

    -- 15 dakikada bir AI'ye tarama ve sohbet daveti planlama.
    if extract(minute from now())::int % 15 = 0 then
      perform private.ai_olay(h.id, 'zamanlayici', jsonb_build_object('is', 'sinyal_tarama'));
      perform private.ai_olay(h.id, 'zamanlayici', jsonb_build_object('is', 'sohbet_daveti_planla'));
    end if;
  end loop;
end;
$$;

-- Refakatçi mesajı hemen iletilsin diye (AI yokken) ekleme anında da tara.
create function private.mesaj_eklendi() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  perform private.kural_tara(new.hasta_id);
  return null;
end;
$$;

create trigger mesaj_eklendi after insert on public.refakatci_mesajlari
for each row execute function private.mesaj_eklendi();

-- RPC'ler (§6.4) -------------------------------------------------------------------

-- AI servisi service_role ile çağırırsa p_hasta_id verir; uygulamada hasta kendi oturumuyla çağırır.
create function public.acil_durum_baslat(tetikleyici text, kanit jsonb default '{}', p_hasta_id uuid default null)
returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  h uuid;
  o uuid;
begin
  if tetikleyici not in ('buton', 'anahtar_kelime', 'ai') then
    raise exception 'Geçersiz tetikleyici: %', tetikleyici;
  end if;
  if (select auth.uid()) is null then
    if coalesce((select auth.role()), '') <> 'service_role' then
      raise exception 'Yetkisiz.' using errcode = '42501';
    end if;
    h := p_hasta_id;
  else
    h := private.cagiran_hasta();
  end if;
  if h is null then
    raise exception 'Hasta bulunamadı.';
  end if;

  o := private.aktif_acil(h);
  if o is not null then
    -- Doğrulama beklerken açık bir acil gelirse beklemeden refakatçiye geç.
    if (select adim from public.acil_olaylari where id = o) = 'dogrulama' then
      perform private.acil_adima_gec(o, 'refakatci_1');
    end if;
    return jsonb_build_object('olay_id', o, 'yeni', false);
  end if;

  insert into public.acil_olaylari (hasta_id, tetikleyici, adim, kanit)
  values (h, tetikleyici, 'dogrulama', coalesce(kanit, '{}'))
  returning id into o;
  perform private.acil_adima_gec(o, 'refakatci_1');
  return jsonb_build_object('olay_id', o, 'yeni', true);
end;
$$;

create function public.iyi_misin_cevapla(olay_id uuid, iyi boolean) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  o public.acil_olaylari;
begin
  select * into o from public.acil_olaylari where id = olay_id;
  if o.id is null or not public.hasta_sahibi(o.hasta_id) then
    raise exception 'Olay bulunamadı.' using errcode = '42501';
  end if;
  update public.hasta_ciktilari set cevap = case when iyi then 'iyiyim' else 'yardim' end, okundu_zamani = now()
  where id = (select id from public.hasta_ciktilari where hasta_id = o.hasta_id and tur = 'iyi_misin'
              order by olusturuldu desc limit 1);
  if o.adim = 'dogrulama' then
    if iyi then
      perform private.acil_adima_gec(o.id, 'kapandi', 'hasta_iyi');
    else
      perform private.acil_adima_gec(o.id, 'refakatci_1');
    end if;
  end if;
  return jsonb_build_object('adim', (select adim from public.acil_olaylari where id = o.id));
end;
$$;

create function public.acil_yardim_ara(olay_id uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  o public.acil_olaylari;
begin
  select * into o from public.acil_olaylari where id = olay_id;
  if o.id is null or not public.hasta_sahibi(o.hasta_id) then
    raise exception 'Olay bulunamadı.' using errcode = '42501';
  end if;
  perform private.acil_adima_gec(o.id, 'arama_ekrani');
  return jsonb_build_object('adim', 'arama_ekrani');
end;
$$;

create function public.ilac_alindi(ilac_saati_id uuid, kaynak public.ilac_kaynagi) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  s public.ilac_saatleri;
  v_tarih date;
  zaman timestamptz;
begin
  select * into s from public.ilac_saatleri where id = ilac_saati_id;
  if s.id is null or not public.erisebilir(s.hasta_id) then
    raise exception 'İlaç saati bulunamadı.' using errcode = '42501';
  end if;
  v_tarih := private.yerel(s.hasta_id)::date;

  -- K9: unique(ilac_saati_id, tarih) çift dozu veritabanı düzeyinde engeller.
  insert into public.ilac_kayitlari (hasta_id, ilac_saati_id, tarih, alindi_zamani, kaynak)
  values (s.hasta_id, s.id, v_tarih, private.hasta_simdi(s.hasta_id), kaynak)
  on conflict on constraint ilac_kayitlari_ilac_saati_id_tarih_key do nothing
  returning alindi_zamani into zaman;

  if zaman is null then
    select k.alindi_zamani into zaman from public.ilac_kayitlari k
    where k.ilac_saati_id = s.id and k.tarih = v_tarih;
    return jsonb_build_object('durum', 'zaten_alindi', 'zaman', zaman);
  end if;
  return jsonb_build_object('durum', 'kaydedildi', 'zaman', zaman);
end;
$$;

create function public.bildirimi_ustlen(bildirim_id uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  b public.bildirimler;
  ben text;
begin
  select * into b from public.bildirimler where id = bildirim_id;
  if b.id is null then
    raise exception 'Bildirim bulunamadı.';
  end if;
  perform private.refakatci_yetkisi(b.hasta_id);

  update public.bildirimler set durum = 'ustlenildi', ustlenen_id = (select auth.uid()) where id = b.id;
  if b.acil_olay_id is not null and exists (
    select 1 from public.acil_olaylari where id = b.acil_olay_id and adim <> 'kapandi'
  ) then
    update public.bildirimler set durum = 'ustlenildi', ustlenen_id = (select auth.uid())
    where acil_olay_id = b.acil_olay_id and durum not in ('ustlenildi', 'cozuldu');
    perform private.acil_adima_gec(b.acil_olay_id, 'kapandi', 'ustlenildi');
    select split_part(ad, ' ', 1) into ben from public.profiller where user_id = (select auth.uid());
    perform private.cikti(b.hasta_id, 'sakinlestirme', coalesce(ben, 'Yakının') || ' durumu biliyor ve seninle ilgileniyor. Sakin ol, yalnız değilsin.');
  end if;
  return jsonb_build_object('durum', 'ustlenildi');
end;
$$;

create function public.bildirim_goruldu(bildirim_id uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare
  b public.bildirimler;
begin
  select * into b from public.bildirimler where id = bildirim_id;
  if b.id is null then
    return;
  end if;
  perform private.refakatci_yetkisi(b.hasta_id);
  update public.bildirimler set durum = 'goruldu' where id = b.id and durum in ('yeni', 'iletildi');
end;
$$;

create function public.geri_bildirim_ver(bildirim_id uuid, gb public.geri_bildirim, "not" text default null)
returns void
language plpgsql security definer set search_path = '' as $$
declare
  b public.bildirimler;
begin
  select * into b from public.bildirimler where id = bildirim_id;
  if b.id is null then
    raise exception 'Bildirim bulunamadı.';
  end if;
  perform private.refakatci_yetkisi(b.hasta_id);
  update public.bildirimler
  set geri_bildirim = gb, durum = case when durum = 'ustlenildi' then durum else 'cozuldu' end
  where id = b.id;
  if nullif(trim(coalesce("not", '')), '') is not null then
    insert into public.notlar (hasta_id, yazan_id, metin) values (b.hasta_id, (select auth.uid()), trim("not"));
  end if;
  perform private.ai_olay(b.hasta_id, 'veri_degisti',
    jsonb_build_object('tablo', 'bildirimler', 'kayit_id', b.id, 'geri_bildirim', gb));
end;
$$;

create function public.heartbeat(pil int, konum_izni boolean, bildirim_izni boolean) returns void
language plpgsql security definer set search_path = '' as $$
declare
  h uuid := private.cagiran_hasta();
begin
  if h is null then
    raise exception 'Yalnızca hasta cihazı heartbeat gönderebilir.' using errcode = '42501';
  end if;
  insert into public.cihaz_durumu (hasta_id, son_sinyal, pil, konum_izni, bildirim_izni)
  values (h, private.hasta_simdi(h), heartbeat.pil, heartbeat.konum_izni, heartbeat.bildirim_izni)
  on conflict (hasta_id) do update
  set son_sinyal = excluded.son_sinyal, pil = excluded.pil,
      konum_izni = excluded.konum_izni, bildirim_izni = excluded.bildirim_izni;
end;
$$;

create function public.rapor_olustur(p_hasta_id uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
begin
  perform private.refakatci_yetkisi(p_hasta_id);
  return private.aksam_raporu(p_hasta_id);
end;
$$;

-- Demo araçları (§11.2): yalnızca bağlı refakatçi çağırabilir. ------------------------

create function public.demo_saat_ileri(p_hasta_id uuid, p_dakika int) returns void
language plpgsql security definer set search_path = '' as $$
declare
  fark interval := make_interval(mins => p_dakika);
begin
  perform private.refakatci_yetkisi(p_hasta_id);
  update public.hastalar set demo_saat_farki = demo_saat_farki + fark where id = p_hasta_id;
  -- Telefon canlı kabul edilir; yoksa her saat atlaması "telefon sessiz" uyarısı üretirdi.
  update public.cihaz_durumu set son_sinyal = son_sinyal + fark where hasta_id = p_hasta_id;
  perform private.kural_tara(p_hasta_id);
end;
$$;

create function public.demo_sifirla(p_hasta_id uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare
  o uuid;
  h public.hastalar;
begin
  perform private.refakatci_yetkisi(p_hasta_id);
  for o in select id from public.acil_olaylari where hasta_id = p_hasta_id and adim <> 'kapandi' loop
    perform private.acil_adima_gec(o, 'kapandi', 'demo_sifirlama');
  end loop;
  update public.hastalar set demo_saat_farki = interval '0' where id = p_hasta_id returning * into h;
  update public.cihaz_durumu set son_sinyal = now(), pil = 64 where hasta_id = p_hasta_id;
  update public.bildirimler set durum = 'cozuldu' where hasta_id = p_hasta_id and durum in ('yeni', 'iletildi', 'goruldu');
  insert into public.konumlar (hasta_id, enlem, boylam, dogruluk_m) values (p_hasta_id, h.ev_enlem, h.ev_boylam, 10);
end;
$$;

create function public.demo_senaryo(p_hasta_id uuid, p_senaryo text) returns void
language plpgsql security definer set search_path = '' as $$
declare
  s public.ilac_saatleri;
  o public.acil_olaylari;
begin
  perform private.refakatci_yetkisi(p_hasta_id);
  case p_senaryo
    when 'ilac_saati' then
      select * into s from public.ilac_saatleri where hasta_id = p_hasta_id
      order by abs(extract(epoch from (private.yerel(p_hasta_id)::time - saat))) limit 1;
      perform private.cikti(p_hasta_id, 'hatirlatma',
        'Saat ' || to_char(s.saat, 'HH24:MI') || '. ' || initcap(s.etiket) || ' zamanı. İçince "İçtim" düğmesine bas.');
    when 'heartbeat_kesildi' then
      update public.cihaz_durumu set son_sinyal = private.hasta_simdi(p_hasta_id) - interval '40 minutes'
      where hasta_id = p_hasta_id;
      perform private.kural_tara(p_hasta_id);
    when 'pil_dusuk' then
      update public.cihaz_durumu set pil = 15 where hasta_id = p_hasta_id;
    when 'sohbet_daveti' then
      perform private.cikti(p_hasta_id, 'sohbet_daveti',
        'Merhaba ' || private.ad(p_hasta_id) || '! Bugün neler yaptın? Biraz sohbet edelim mi?');
    when 'acil_ilerlet' then
      select * into o from public.acil_olaylari where id = private.aktif_acil(p_hasta_id);
      if o.id is not null then
        perform private.acil_adima_gec(o.id, case o.adim
          when 'dogrulama' then 'refakatci_1'
          when 'refakatci_1' then 'refakatci_2'
          when 'refakatci_2' then 'hasta_sorusu'
          else 'arama_ekrani' end::public.acil_adimi);
      end if;
    when 'aksam_raporu' then
      perform private.aksam_raporu(p_hasta_id);
    else
      raise exception 'Bilinmeyen senaryo: %', p_senaryo;
  end case;
end;
$$;

revoke execute on function
  public.acil_durum_baslat(text, jsonb, uuid),
  public.iyi_misin_cevapla(uuid, boolean),
  public.acil_yardim_ara(uuid),
  public.ilac_alindi(uuid, public.ilac_kaynagi),
  public.bildirimi_ustlen(uuid),
  public.bildirim_goruldu(uuid),
  public.geri_bildirim_ver(uuid, public.geri_bildirim, text),
  public.heartbeat(int, boolean, boolean),
  public.rapor_olustur(uuid),
  public.demo_saat_ileri(uuid, int),
  public.demo_sifirla(uuid),
  public.demo_senaryo(uuid, text)
from public, anon;

grant execute on function
  public.acil_durum_baslat(text, jsonb, uuid),
  public.iyi_misin_cevapla(uuid, boolean),
  public.acil_yardim_ara(uuid),
  public.ilac_alindi(uuid, public.ilac_kaynagi),
  public.bildirimi_ustlen(uuid),
  public.bildirim_goruldu(uuid),
  public.geri_bildirim_ver(uuid, public.geri_bildirim, text),
  public.heartbeat(int, boolean, boolean),
  public.rapor_olustur(uuid),
  public.demo_saat_ileri(uuid, int),
  public.demo_sifirla(uuid),
  public.demo_senaryo(uuid, text)
to authenticated;

-- Zamanlayıcı (§8) ------------------------------------------------------------------
-- Acil zinciri 15 sn çözünürlükle ilerler; 60 sn doğrulama için yeterli.

select cron.schedule('myosa-acil-zinciri', '15 seconds', $$select private.acil_zinciri_ilerlet()$$);
select cron.schedule('myosa-kural-tarama', '* * * * *', $$select private.kural_tara()$$);
