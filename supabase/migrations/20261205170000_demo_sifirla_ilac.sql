-- Demo sıfırlanınca bugünkü ilaç teyitleri de silinir; yoksa sahnede "İçtim" akışı
-- ikinci kez gösterilemez (K9 çift doz engeli devreye girer).
create or replace function public.demo_sifirla(p_hasta_id uuid) returns void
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
  delete from public.ilac_kayitlari
    where hasta_id = p_hasta_id and tarih = (now() at time zone h.saat_dilimi)::date;
  update public.cihaz_durumu set son_sinyal = now(), pil = 64 where hasta_id = p_hasta_id;
  update public.bildirimler set durum = 'cozuldu' where hasta_id = p_hasta_id and durum in ('yeni', 'iletildi', 'goruldu');
  insert into public.konumlar (hasta_id, enlem, boylam, dogruluk_m) values (p_hasta_id, h.ev_enlem, h.ev_boylam, 10);
end;
$$;

revoke execute on function public.demo_sifirla(uuid) from public, anon;
grant execute on function public.demo_sifirla(uuid) to authenticated;
