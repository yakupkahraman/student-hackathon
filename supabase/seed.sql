-- Myosa demo verisi: tamamen sentetik (§11.1).
-- Şifre repo'ya girmesin diye çalıştırmadan önce verilir:
--   select set_config('myosa.demo_sifre', '<şifre>', false);
-- Tekrar çalıştırılabilir: önce demo hesaplarını (ve cascade ile tüm verilerini) siler.

do $$
declare
  sifre text := current_setting('myosa.demo_sifre', true);
  ayse uuid := '00000000-0000-4000-a000-000000000001';
  ahmet uuid := '00000000-0000-4000-a000-000000000002';
  zeynep uuid := '00000000-0000-4000-a000-000000000003';
  hasta uuid := '00000000-0000-4000-b000-000000000001';
  kullanici record;
  sabah uuid;
  aksam uuid;
  gun int;
  -- Veritabanı UTC'de çalışır; saatler hastanın yerel saati olarak yazılmalı.
  tz constant text := 'Europe/Istanbul';
  bugun constant date := (now() at time zone tz)::date;
begin
  if sifre is null or length(sifre) < 8 then
    raise exception 'myosa.demo_sifre ayarlanmamış (en az 8 karakter).';
  end if;

  delete from auth.users where id in (ayse, ahmet, zeynep);

  for kullanici in
    select * from (values
      (ayse, 'ayse@myosa.demo'),
      (ahmet, 'ahmet@myosa.demo'),
      (zeynep, 'zeynep@myosa.demo')
    ) as t(id, email)
  loop
    insert into auth.users (
      instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
      raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
      confirmation_token, email_change, email_change_token_new, recovery_token
    ) values (
      '00000000-0000-0000-0000-000000000000', kullanici.id, 'authenticated', 'authenticated',
      kullanici.email, extensions.crypt(sifre, extensions.gen_salt('bf')), now(),
      '{"provider":"email","providers":["email"]}', '{}', now(), now(), '', '', '', ''
    );
    insert into auth.identities (id, user_id, provider_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
    values (
      gen_random_uuid(), kullanici.id, kullanici.id::text,
      jsonb_build_object('sub', kullanici.id::text, 'email', kullanici.email, 'email_verified', true),
      'email', now(), now(), now()
    );
  end loop;

  insert into public.profiller (user_id, rol, ad, telefon) values
    (ayse, 'hasta', 'Ayşe Yılmaz', '+905550000001'),
    (ahmet, 'refakatci', 'Ahmet Yılmaz', '+905550000002'),
    (zeynep, 'refakatci', 'Zeynep Yılmaz', '+905550000003');

  insert into public.hastalar (
    id, user_id, takma_ad, gercek_ad, evre, adres_metni, ev_enlem, ev_boylam, profil
  ) values (
    hasta, ayse, 'A. Hanım', 'Ayşe Yılmaz', 'hafif',
    'Örnek Sokak No: 5 Daire: 3, Beşiktaş, İstanbul', 41.0478, 29.0083,
    jsonb_build_object(
      'yas', 74,
      'meslek', 'emekli terzi',
      'aile', jsonb_build_array(
        jsonb_build_object('ad', 'Ahmet', 'yakinlik', 'oğlu', 'not', 'Her akşam arar.'),
        jsonb_build_object('ad', 'Zeynep', 'yakinlik', 'kızı', 'not', 'Pazar günleri ziyarete gelir.'),
        jsonb_build_object('ad', 'Deniz', 'yakinlik', 'torunu', 'not', '8 yaşında.')
      ),
      'vefat_eden_yakinlar', jsonb_build_array(
        jsonb_build_object(
          'ad', 'Mehmet', 'yakinlik', 'eşi',
          'sorulursa', 'Mehmet Bey''i çok sevdiğini biliyoruz. Onunla ilgili bir anını anlatmak ister misin?'
        )
      ),
      'rutin', jsonb_build_array(
        'Sabah 08:30 kahvaltı, ardından sabah ilacı',
        'Salı ve cumartesi sabahları Beşiktaş çarşısına alışverişe gider',
        'Öğleden sonra Yıldız Parkı''nda kısa yürüyüş',
        'Akşam 21:00 ilacı, 22:30 yatar'
      ),
      'sakinlestirenler', jsonb_build_array('Zeki Müren şarkıları', 'dikiş makinesinden söz etmek', 'torunu Deniz''in fotoğrafları'),
      'tetikleyiciler', jsonb_build_array('kalabalık ve gürültü', 'acele ettirilmek', 'eşinin vefatının hatırlatılması'),
      'telefon_aliskanligi', 'Telefonu genelde mutfak tezgâhında bırakır.',
      'riskli_yerler', jsonb_build_array('Barbaros Bulvarı karşıya geçiş', 'sahil yolu')
    )
  );

  insert into public.baglantilar (hasta_id, refakatci_id, sira, hasta_onayi, refakatci_onayi, yasal_temsilci) values
    (hasta, ahmet, 1, true, true, true),
    (hasta, zeynep, 2, true, true, false);

  insert into public.riza_kayitlari (hasta_id, user_id, tur, verildi)
  select hasta, ayse, t, true
  from unnest(enum_range(null::public.riza_turu)) as t;

  insert into public.guvenli_bolgeler (hasta_id, ad, enlem, boylam, yaricap_m, izinli_bas, izinli_bit) values
    (hasta, 'Ev', 41.0478, 29.0083, 150, null, null),
    (hasta, 'Beşiktaş Çarşı', 41.0429, 29.0055, 250, '08:00', '19:00'),
    (hasta, 'Yıldız Parkı', 41.0494, 29.0127, 300, '09:00', '18:00');

  insert into public.ilac_saatleri (hasta_id, saat, etiket) values (hasta, '09:00', 'sabah ilacı') returning id into sabah;
  insert into public.ilac_saatleri (hasta_id, saat, etiket) values (hasta, '21:00', 'akşam ilacı') returning id into aksam;

  -- Son 7 gün: akşam ilacı iki kez teyitsiz kalmış olsun ki refakatçi panelinde örüntü görünsün.
  for gun in 1..7 loop
    insert into public.ilac_kayitlari (hasta_id, ilac_saati_id, tarih, alindi_zamani, kaynak)
    values (hasta, sabah, bugun - gun, ((bugun - gun) + time '09:12') at time zone tz, 'hasta_beyan');
    if gun not in (2, 5) then
      insert into public.ilac_kayitlari (hasta_id, ilac_saati_id, tarih, alindi_zamani, kaynak)
      values (hasta, aksam, bugun - gun, ((bugun - gun) + time '21:20') at time zone tz, 'hasta_buton');
    end if;
  end loop;

  insert into public.takvim (hasta_id, baslik, baslangic, bitis, yer_adi, ekleyen_id, ekleyen_rol) values
    (hasta, 'Çarşıya alışveriş', (bugun + time '11:00') at time zone tz, (bugun + time '12:30') at time zone tz, 'Beşiktaş Çarşı', ahmet, 'refakatci'),
    (hasta, 'Zeynep ziyarete geliyor', (bugun + 1 + time '15:00') at time zone tz, (bugun + 1 + time '18:00') at time zone tz, 'Ev', zeynep, 'refakatci'),
    (hasta, 'Göz doktoru kontrolü', (bugun + 3 + time '10:30') at time zone tz, (bugun + 3 + time '11:30') at time zone tz, 'Beşiktaş Sağlık Merkezi', ahmet, 'refakatci');

  insert into public.notlar (hasta_id, yazan_id, metin, zaman) values
    (hasta, ahmet, 'Salı ve cumartesi sabahları çarşıya gider, bu normal.', now() - interval '6 days'),
    (hasta, zeynep, 'Akşamüstü 17:00 civarı huzursuzlanabiliyor; Zeki Müren açınca sakinleşiyor.', now() - interval '3 days');

  insert into public.konumlar (hasta_id, zaman, enlem, boylam, dogruluk_m, bilinen_yer, bolge_ici) values
    (hasta, now() - interval '40 minutes', 41.0478, 29.0083, 12, 'Ev', true);

  insert into public.cihaz_durumu (hasta_id, son_sinyal, pil, konum_izni, bildirim_izni)
  values (hasta, now() - interval '3 minutes', 64, true, true);

  insert into public.kayitlar (hasta_id, zaman, transkript, yapilandirilmis) values
    (hasta, now() - interval '2 hours', 'Çaydanlığı ocağa koydum, Ahmet gelince çay içeceğiz.',
     '{"eylem":"çaydanlığı ocağa koydu","yer_beyani":"Ev","duygu":"sakin"}'),
    (hasta, now() - interval '50 minutes', 'Ben bugün ilacımı içtim mi?',
     '{"soru":"ilaç","tekrar_eden_soru":true,"duygu":"endişeli"}'),
    -- Sunumdaki an: "Ben ne yapıyordum?" sorusuna Myosa bu sözü geri verir ("…söylemiştin").
    -- Saat seed'in çalıştığı ana göre yazılır ki demo hangi saatte kaydedilirse kayıt hep "az önce" olsun.
    (hasta, now() - interval '20 minutes',
     'Eczaneye gideceğim, ilaçlarımı alacağım. Saat ' || to_char((now() + interval '15 minutes') at time zone tz, 'HH24:MI') || ' gibi çıkarım.',
     '{"eylem":"eczaneye gidecek","duygu":"sakin"}');

  insert into public.bildirimler (hasta_id, seviye, kaynak, sinyal, baslik, metin, kanit, olusturuldu, durum) values
    (hasta, 'sari', 'kural', 'ilac_teyidi_yok', 'Akşam ilacı teyit edilmedi',
     'Dün 21:00 ilacı için teyit gelmedi.', '{}', now() - interval '18 hours', 'goruldu');
end;
$$;
