-- Myosa AI şeması.
--
-- NE: AI servisinin iç tabloları (`ai` şeması) ve servisin ham SQL çalıştırdığı iki RPC
--     (`public.ai_sorgu`, `public.ai_calistir`).
-- NEDEN: AI servisi tek veri kaynağı olarak Supabase'i kullanır; ortak veri (hasta, ilaç, konum,
--     bildirim...) `public` tablolarında, AI'nin kendi hafızası/gözlemleri `ai` şemasında durur.
--     Servis SQLite'ta da çalışabildiği için aynı SQL iki tarafta koşar: zaman alanları ISO-8601
--     TEXT, bayraklar INTEGER (0/1), JSON alanlar TEXT olarak tutulur (jsonb değil).
-- NASIL ERİŞİLİR: yalnızca service_role ile (SUPABASE_SERVICE_KEY), REST üzerinden
--     POST /rest/v1/rpc/ai_sorgu  {"sql": "... $1 ...", "params": ["..."]}   -> jsonb dizi
--     POST /rest/v1/rpc/ai_calistir {...}                                    -> etkilenen satır sayısı
--     `ai` şeması PostgREST'e açılmaz; tablolarda RLS açık ve politika yoktur (anon/authenticated göremez).
-- Parametreler: SQL içinde $1..$n; her değer quote_nullable ile TİPSİZ literal olarak yerleştirilir,
--     Postgres tipi bağlamdan çıkarır (uuid, integer, timestamptz, jsonb kolonlarına yazmak yeterli).
-- Kohort: araştırma kohortu sentetik hastalardır ve public.hastalar'da yoktur; o tablolarda
--     patient_id FK'siz TEXT'tir. Gerçek hastaya bağlı tablolarda uuid + FK (cascade) vardır.

create schema if not exists ai;

-- Hafıza ---------------------------------------------------------------------

create table ai.persons (
  id text primary key default gen_random_uuid()::text,
  patient_id uuid not null references public.hastalar (id) on delete cascade,
  name text not null,
  relation text,
  description text,
  photo_ref text,
  status text default 'approved',          -- approved | pending
  source text default 'hasta',             -- profil | hasta
  deceased integer default 0,
  note text,
  created_at text
);
create index on ai.persons (patient_id);

create table ai.memories (
  id text primary key default gen_random_uuid()::text,
  patient_id uuid not null references public.hastalar (id) on delete cascade,
  kind text not null default 'event',      -- event | fact | preference
  content text not null,
  person_id text,
  place_name text,
  occurred_at text,
  status text not null default 'pending',  -- pending | approved | rejected | conflict | superseded
  source text not null,                    -- patient | family | system
  conflict_with text,
  created_by_agent text,
  conversation_id text,
  embedding text,                          -- JSON float listesi
  created_at text,
  reviewed_at text,
  reviewed_by text,
  superseded_by text
);
create index on ai.memories (patient_id, status);

create table ai.messages (
  id text primary key default gen_random_uuid()::text,
  patient_id uuid not null references public.hastalar (id) on delete cascade,
  conversation_id text not null,
  ts text not null,
  speaker text not null,                   -- patient | caregiver | assistant
  text text not null
);
create index on ai.messages (patient_id, conversation_id, ts);

create table ai.reminders (
  id text primary key default gen_random_uuid()::text,
  patient_id uuid not null references public.hastalar (id) on delete cascade,
  scheduled_for text not null,
  kind text not null,                      -- medication | meal | water | walk | call | other
  message text not null,
  fixed integer default 0,
  status text default 'scheduled',
  created_by text
);
create index on ai.reminders (patient_id, scheduled_for);

-- Gözlem ve ölçümler (kohort hastaları da bu tablolara yazar: patient_id FK'siz) ----------

create table ai.recall_events (
  id text primary key default gen_random_uuid()::text,
  patient_id text not null,
  ts text not null,
  topic text not null,
  outcome text not null,                   -- remembered | forgot | repeated_question | confused
  detail text,
  conversation_id text
);
create index on ai.recall_events (patient_id, ts);

create table ai.observations (
  id text primary key default gen_random_uuid()::text,
  patient_id text not null,
  ts text not null,
  kind text not null,                      -- agitation | mood | sleep | appetite | repeat_question | wandering | other
  severity integer default 1,
  note text,
  source text
);
create index on ai.observations (patient_id, ts);

create table ai.vitals (
  id text primary key default gen_random_uuid()::text,
  patient_id text not null,
  ts text not null,
  heart_rate integer,
  steps integer
);
create index on ai.vitals (patient_id, ts);

create table ai.sleep_sessions (
  id text primary key default gen_random_uuid()::text,
  patient_id text not null,
  "date" text not null,
  minutes integer,
  awakenings integer
);
create index on ai.sleep_sessions (patient_id, "date");

-- Koçluk ---------------------------------------------------------------------

create table ai.strategies (
  id text primary key default gen_random_uuid()::text,
  patient_id text not null,
  name text not null,
  description text,
  tried integer default 0,
  succeeded integer default 0
);
create index on ai.strategies (patient_id);

create table ai.strategy_outcomes (
  id text primary key default gen_random_uuid()::text,
  patient_id text not null,
  strategy_id text not null,
  ts text not null,
  worked integer,                          -- 1 | 0 | null
  note text
);
create index on ai.strategy_outcomes (patient_id, ts);

create table ai.guidance (
  id text primary key default gen_random_uuid()::text,
  title text not null,
  content text not null,
  source text not null,
  tags text,
  embedding text
);

-- Araştırma -------------------------------------------------------------------

create table ai.cohort_patients (
  id text primary key,
  pseudonym text not null,
  birth_year integer,
  profile text,                            -- JSON
  created_at text
);

create table ai.research_consent (
  patient_id text primary key,
  consent integer not null default 0,
  consented_at text
);

-- Denetim ------------------------------------------------------------------------

create table ai.audit_log (
  id text primary key default gen_random_uuid()::text,
  ts text not null,
  patient_id text,
  agent_role text,
  conversation_id text,
  server text,
  tool text,
  details text
);
create index on ai.audit_log (patient_id, ts);

-- RLS: açık, politika yok -> yalnızca service_role (RLS'i atlar) erişir ------------------

alter table ai.persons enable row level security;
alter table ai.memories enable row level security;
alter table ai.messages enable row level security;
alter table ai.reminders enable row level security;
alter table ai.recall_events enable row level security;
alter table ai.observations enable row level security;
alter table ai.vitals enable row level security;
alter table ai.sleep_sessions enable row level security;
alter table ai.strategies enable row level security;
alter table ai.strategy_outcomes enable row level security;
alter table ai.guidance enable row level security;
alter table ai.cohort_patients enable row level security;
alter table ai.research_consent enable row level security;
alter table ai.audit_log enable row level security;

grant usage on schema ai to service_role;
grant all on all tables in schema ai to service_role;
alter default privileges in schema ai grant all on tables to service_role;

-- Ham SQL RPC'leri ------------------------------------------------------------------
-- security invoker: çağıran rol service_role olduğundan RLS'i atlar; başkası çağıramaz (revoke).
-- timezone Istanbul: timestamptz kolonlarına yazılan naive ISO değerler hasta yerel saati sayılır
-- ve timestamptz sonuçlar +03:00 ofsetiyle döner.

-- $1..$n yer tutucularını quote_nullable literalleriyle değiştirir.
-- Tek geçişle soldan sağa ilerler (replace döngüsüne göre fark: bir parametre değerinin içindeki
-- "$2" gibi metinler yeniden değiştirilmez). $10, $1 olarak okunmaz (\d+ açgözlü).
create or replace function ai.sql_yerlestir(sql text, params jsonb)
returns text
language plpgsql
immutable
set search_path = ai, public, extensions
as $$
declare
  kalan text := rtrim(btrim(sql), ';');
  cikti text := '';
  n int := jsonb_array_length(coalesce(params, '[]'::jsonb));
  m text;
  p int;
  k int;
begin
  loop
    m := substring(kalan from '\$[0-9]+');
    exit when m is null;
    p := strpos(kalan, m);
    k := substr(m, 2)::int;
    cikti := cikti || left(kalan, p - 1);
    if k between 1 and n then
      cikti := cikti || quote_nullable(params ->> (k - 1));
    else
      cikti := cikti || m;
    end if;
    kalan := substr(kalan, p + length(m));
  end loop;
  return cikti || kalan;
end;
$$;

create or replace function public.ai_sorgu(sql text, params jsonb default '[]')
returns jsonb
language plpgsql
security invoker
set search_path = ai, public, extensions
set timezone = 'Europe/Istanbul'
as $$
declare
  sonuc jsonb;
begin
  execute 'select coalesce(jsonb_agg(t), ''[]''::jsonb) from (' || ai.sql_yerlestir(sql, params) || ') t'
    into sonuc;
  return sonuc;
end;
$$;

create or replace function public.ai_calistir(sql text, params jsonb default '[]')
returns integer
language plpgsql
security invoker
set search_path = ai, public, extensions
set timezone = 'Europe/Istanbul'
as $$
declare
  n integer;
begin
  execute ai.sql_yerlestir(sql, params);
  get diagnostics n = row_count;
  return n;
end;
$$;

revoke execute on function ai.sql_yerlestir(text, jsonb) from public, anon, authenticated;
grant execute on function ai.sql_yerlestir(text, jsonb) to service_role;
revoke execute on function public.ai_sorgu(text, jsonb), public.ai_calistir(text, jsonb) from public, anon, authenticated;
grant execute on function public.ai_sorgu(text, jsonb), public.ai_calistir(text, jsonb) to service_role;
