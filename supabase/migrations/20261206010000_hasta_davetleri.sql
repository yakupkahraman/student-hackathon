-- Hasta bağlama (§9.3 onboarding): refakatçi hastayı ekler ve 6 haneli bir kod alır;
-- hasta kendi telefonunda yalnızca bu kodu girer. Hasta e-posta/şifre kullanmaz,
-- uygulama ona anonim bir Supabase hesabı açar ve kod o hesabı hastaya dönüştürür.
-- Mevcut tabloların kolonları değişmez; hastalar/profiller/baglantilar satırları burada yazılır.

create table public.hasta_davetleri (
  kod text primary key check (kod ~ '^[0-9]{6}$'),
  refakatci_id uuid not null references auth.users (id) on delete cascade,
  gercek_ad text not null,
  takma_ad text not null,
  evre public.evre not null,
  olusturuldu timestamptz not null default now(),
  son_kullanma timestamptz not null default now() + interval '24 hours',
  kullanildi timestamptz,
  hasta_id uuid references public.hastalar (id) on delete set null
);
create index on public.hasta_davetleri (refakatci_id);

alter table public.hasta_davetleri enable row level security;

-- Refakatçi yalnızca kendi davetlerini görür; yazma yalnızca aşağıdaki RPC'lerle.
create policy davet_oku on public.hasta_davetleri for select to authenticated
using (refakatci_id = (select auth.uid()));

create function public.hasta_daveti_olustur(p_gercek_ad text, p_takma_ad text, p_evre public.evre)
returns text
language plpgsql security definer set search_path = '' as $$
declare
  v_kod text;
begin
  if not exists (
    select 1 from public.profiller where user_id = (select auth.uid()) and rol = 'refakatci'
  ) then
    raise exception 'Yalnızca refakatçi hasta ekleyebilir.' using errcode = '42501';
  end if;
  if coalesce(trim(p_gercek_ad), '') = '' or coalesce(trim(p_takma_ad), '') = '' then
    raise exception 'Ad ve hitap boş olamaz.' using errcode = '22023';
  end if;

  -- Aynı refakatçinin kullanılmamış eski kodları geçersiz olur; ekranda hep tek kod görünür.
  delete from public.hasta_davetleri
  where refakatci_id = (select auth.uid()) and kullanildi is null;

  loop
    v_kod := lpad((floor(random() * 1000000))::int::text, 6, '0');
    begin
      insert into public.hasta_davetleri (kod, refakatci_id, gercek_ad, takma_ad, evre)
      values (v_kod, (select auth.uid()), trim(p_gercek_ad), trim(p_takma_ad), p_evre);
      exit;
    exception when unique_violation then
      -- Çakışan kod: süresi geçmiş olanı temizle ve yeniden dene.
      delete from public.hasta_davetleri
      where kod = v_kod and (kullanildi is not null or son_kullanma < now());
    end;
  end loop;
  return v_kod;
end;
$$;

create function public.hasta_davetini_kullan(p_kod text)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_kullanici uuid := (select auth.uid());
  d public.hasta_davetleri;
  v_hasta uuid;
begin
  if v_kullanici is null then
    raise exception 'Oturum yok.' using errcode = '42501';
  end if;
  if exists (select 1 from public.profiller where user_id = v_kullanici) then
    raise exception 'Bu cihaz zaten bir hesaba bağlı.' using errcode = '42501';
  end if;

  select * into d from public.hasta_davetleri
  where kod = trim(p_kod) and kullanildi is null and son_kullanma > now()
  for update;
  if d.kod is null then
    raise exception 'Kod geçersiz ya da süresi dolmuş.' using errcode = 'P0002';
  end if;

  insert into public.profiller (user_id, rol, ad) values (v_kullanici, 'hasta', d.gercek_ad);
  insert into public.hastalar (user_id, takma_ad, gercek_ad, evre)
  values (v_kullanici, d.takma_ad, d.gercek_ad, d.evre)
  returning id into v_hasta;
  -- Kodu refakatçi verdi, hasta kendi girdi: iki tarafın onayı da bu adımla verilmiş sayılır (§9.3).
  insert into public.baglantilar (hasta_id, refakatci_id, sira, hasta_onayi, refakatci_onayi)
  values (v_hasta, d.refakatci_id, 1, true, true);

  update public.hasta_davetleri set kullanildi = now(), hasta_id = v_hasta where kod = d.kod;
  return v_hasta;
end;
$$;

revoke execute on function public.hasta_daveti_olustur(text, text, public.evre), public.hasta_davetini_kullan(text) from public, anon;
grant execute on function public.hasta_daveti_olustur(text, text, public.evre), public.hasta_davetini_kullan(text) to authenticated;
