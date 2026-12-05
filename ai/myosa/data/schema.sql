-- Myosa: yapay zeka tarafina ait tablolar.
-- SQLite ve Postgres (Supabase) ile uyumlu, sade tipler kullanilir.
-- Kimlikler TEXT (uuid), zamanlar ISO-8601 TEXT, JSON alanlar TEXT.
-- Giris/kullanici tablolari backend ekibindedir; burada sadece patients.id'ye baglanilir.

CREATE TABLE IF NOT EXISTS patients (
    id TEXT PRIMARY KEY,
    pseudonym TEXT NOT NULL,          -- modele giden takma ad (or. "A.T.")
    display_name TEXT NOT NULL,       -- ekranda gorunen ad (modele gitmez)
    birth_year INTEGER,
    profile TEXT,                     -- JSON: meslek, sevdigi seyler vb.
    home_lat REAL,
    home_lon REAL,
    home_address TEXT,
    safe_radius_m REAL DEFAULT 300,
    created_at TEXT
);

-- Hafiza graph'i: kisiler, yerler, anilar
CREATE TABLE IF NOT EXISTS persons (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    name TEXT NOT NULL,
    relation TEXT,                    -- torun, kizi, komsu...
    description TEXT,
    photo_ref TEXT,
    status TEXT DEFAULT 'approved',   -- approved | pending
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS places (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'event',   -- event | fact | preference
    content TEXT NOT NULL,
    person_id TEXT,
    place_id TEXT,
    occurred_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending', -- pending | approved | rejected | conflict | superseded
    source TEXT NOT NULL,                  -- patient | family | system
    conflict_with TEXT,                    -- celisen onayli kaydin id'si
    created_by_agent TEXT,
    conversation_id TEXT,
    embedding TEXT,                        -- JSON float listesi (Supabase'te pgvector)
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

-- Bakim: ilac, rutin, gozlem
CREATE TABLE IF NOT EXISTS medications (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    name TEXT NOT NULL,
    dose TEXT,
    times TEXT NOT NULL,                   -- JSON: ["09:00","21:00"]
    window_minutes INTEGER DEFAULT 120,    -- dozun gecerli sayildigi pencere
    active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS medication_logs (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    medication_id TEXT NOT NULL,
    scheduled_time TEXT NOT NULL,          -- "09:00"
    date TEXT NOT NULL,                    -- "2026-12-05"
    taken_at TEXT NOT NULL,
    source TEXT                            -- patient | family | agent
);

CREATE TABLE IF NOT EXISTS routines (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    title TEXT NOT NULL,
    time TEXT NOT NULL,                    -- "08:00"
    duration_minutes INTEGER DEFAULT 30,
    flexible INTEGER DEFAULT 0,            -- 1: aksam penceresinden kaydirilabilir
    kind TEXT                              -- meal | walk | water | call | activity | sleep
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

-- Giyilebilir saat ve konum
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

CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    label TEXT
);

-- Bildirim ve hatirlatma
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    audience TEXT NOT NULL,                -- patient | family
    level TEXT NOT NULL,                   -- info | warning | emergency
    message TEXT NOT NULL,
    sent_by TEXT NOT NULL,                 -- agent rolu veya 'kural'
    status TEXT DEFAULT 'sent'             -- sent | suppressed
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

-- Raporlar
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    kind TEXT NOT NULL,                    -- daily_family | weekly | doctor
    period_start TEXT,
    period_end TEXT,
    content TEXT NOT NULL,                 -- JSON
    created_at TEXT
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

-- Arastirma onayi (KVKK acik riza)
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

CREATE INDEX IF NOT EXISTS idx_memories_patient ON memories(patient_id, status);
CREATE INDEX IF NOT EXISTS idx_recall_patient ON recall_events(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_obs_patient ON observations(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_vitals_patient ON vitals(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_loc_patient ON locations(patient_id, ts);
CREATE INDEX IF NOT EXISTS idx_medlog_patient ON medication_logs(patient_id, date);
