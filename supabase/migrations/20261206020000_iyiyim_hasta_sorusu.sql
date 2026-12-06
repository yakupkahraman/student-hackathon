-- "Yakınlarına ulaşamadım. Acil yardımı arayalım mı?" (hasta_sorusu) adımında hasta
-- "Hayır, iyiyim" dediğinde olay kapanmıyordu: fonksiyon yalnızca dogrulama adımını işliyordu
-- ve ekran soruda takılı kalıyordu. Artık iyiyim cevabı iki soru adımında da olayı kapatır.
-- Refakatçi aranırken (refakatci_1/2) ve arama ekranında olay hastanın sözüyle kapanmaz.
create or replace function public.iyi_misin_cevapla(olay_id uuid, iyi boolean) returns jsonb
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
  elsif o.adim = 'hasta_sorusu' and iyi then
    perform private.acil_adima_gec(o.id, 'kapandi', 'hasta_iyi');
  end if;
  return jsonb_build_object('adim', (select adim from public.acil_olaylari where id = o.id));
end;
$$;
