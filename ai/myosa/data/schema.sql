-- Myosa: yapay zeka servisine ait IC tablolar (SQLite sozdizimi).
-- Postgres karsiligi: supabase/migrations/20261205180000_ai_sema.sql (ai semasi). Ikisi ayni kolonlara sahip olmali.
-- Kimlikler TEXT (uuid dizgesi), zamanlar ISO-8601 TEXT, JSON alanlar TEXT.
--
-- Ortak veri (hasta, ilac, konum, bildirim, rapor, takvim...) BURADA DEGIL:
-- Supabase'de public tablolardir, SQLite'ta ortak_sqlite.sql aynasidir; erisim myosa/common/kaynak.py uzerinden.
-- Ortak veriye tasinan eski tablolar: patients, medications, medication_logs, locations,
-- notifications, reports, routines, places.

-- Hafiza graph'i: kisiler, anilar
CREATE TABLE IF NOT EXISTS persons (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    name TEXT NOT NULL,
    relation TEXT,                    -- torun, kizi, komsu...
    description TEXT,
    photo_ref TEXT,
    status TEXT DEFAULT 'approved',   -- approved | pending
    source TEXT DEFAULT 'hasta',      -- profil (hastalar.profil'den) | hasta (sohbette ogrenildi)
    deceased INTEGER DEFAULT 0,       -- 1: vefat etmis yakin
    note TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'event',   -- event | fact | preference
    content TEXT NOT NULL,
    person_id TEXT,
    place_name TEXT,                       -- yer artik ayri tablo degil, serbest ad
    occurred_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending', -- pending | approved | rejected | conflict | superseded
    source TEXT NOT NULL,                  -- patient | family | system
    conflict_with TEXT,                    -- celisen onayli kaydin id'si
    created_by_agent TEXT,
    conversation_id TEXT,
    embedding TEXT,                        -- JSON float listesi
    created_at TEXT,
    reviewed_at TEXT,
    reviewed_by TEXT,
    superseded_by TEXT
);

-- Gunluk hatirlama/unutma kayitlari
CREATE TABLE IF NOT EXISTS recall_events (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    topic TEXT NOT NULL,                   -- "Elif'in ziyareti", "ilac saati"
    outcome TEXT NOT NULL,                 -- remembered | forgot | repeated_question | confused
    detail TEXT,
    conversation_id TEXT
);

CREATE TABLE IF NOT EXISTS observations (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,                    -- agitation | mood | sleep | appetite | repeat_question | wandering | other
    severity INTEGER DEFAULT 1,            -- 0..3
    note TEXT,
    source TEXT                            -- family | agent | sensor
);

-- Giyilebilir saat
CREATE TABLE IF NOT EXISTS vitals (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    heart_rate INTEGER,
    steps INTEGER
);

CREATE TABLE IF NOT EXISTS sleep_sessions (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    date TEXT NOT NULL,
    minutes INTEGER,
    awakenings INTEGER
);

CREATE TABLE IF NOT EXISTS reminders (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    scheduled_for TEXT NOT NULL,
    kind TEXT NOT NULL,                    -- medication | meal | water | walk | call | other
    message TEXT NOT NULL,
    fixed INTEGER DEFAULT 0,
    status TEXT DEFAULT 'scheduled',
    created_by TEXT
);

-- Kocluk
CREATE TABLE IF NOT EXISTS strategies (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    tried INTEGER DEFAULT 0,
    succeeded INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS strategy_outcomes (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    worked INTEGER,                        -- 1 | 0 | NULL (henuz bilinmiyor)
    note TEXT
);

CREATE TABLE IF NOT EXISTS guidance (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT NOT NULL,
    tags TEXT,
    embedding TEXT
);

-- Sohbet gecmisi
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    speaker TEXT NOT NULL,                 -- patient | caregiver | assistant
    text TEXT NOT NULL
);

-- Arastirma: sentetik kohort (hastalar tablosunda olmayan hastalar) ve onay (KVKK acik riza)
CREATE TABLE IF NOT EXISTS cohort_patients (
    id TEXT PRIMARY KEY,
    pseudonym TEXT NOT NULL,
    birth_year INTEGER,
    profile TEXT,                          -- JSON
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS research_consent (
    patient_id TEXT PRIMARY KEY,
    consent INTEGER NOT NULL DEFAULT 0,
    consented_at TEXT
);

-- Denetim kaydi: her yazma burada iz birakir
CREATE TABLE IF NOT EXISTS audit_log (
    id TEXT PRIMARY KEY,
    ts TEXT NOT NULL,
    patient_id TEXT,
    agent_role TEXT,
    conversation_id TEXT,
    server TEXT,
    tool TEXT,
    details TEXT
);

CREATE INDEX IF NOT EXISTS idx_persons_patient ON persons(patient_id);
CREATE INDEX IF NOT EXISTS idx_memories_patient ON memories(patient_id, status);
CREATE INDEX IF NOT EXISTS idx_recall_patient ON recall_events(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_obs_patient ON observations(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_vitals_patient ON vitals(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_sleep_patient ON sleep_sessions(patient_id, date);
CREATE INDEX IF NOT EXISTS idx_reminders_patient ON reminders(patient_id, scheduled_for);
CREATE INDEX IF NOT EXISTS idx_strategies_patient ON strategies(patient_id);
CREATE INDEX IF NOT EXISTS idx_outcomes_patient ON strategy_outcomes(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(patient_id, conversation_id, ts);
CREATE INDEX IF NOT EXISTS idx_audit_patient ON audit_log(patient_id, ts);
