# Myosa

**Alzheimer ve demansla yaşayan kişinin yanında, sesli bir yol arkadaşı.**

> Meta & YTU Startup House Student Hackathon 2026 · **A2: Health & Wellbeing**

Myosa, hastayla gün boyu sabırla konuşan bir mobil uygulamadır. Hastanın anlattıklarından kişisel bir hafıza oluşturur, konumunu ve takvimini bu bağlamla birlikte yorumlar. Hastanın yakını (refakatçi) aynı uygulamayı ikinci bir rolle kullanır ve yalnızca gerçek bir risk olduğunda, kanıtıyla birlikte bildirim alır.

- **Hasta için:** "Ben ne yapıyordum?", "İlacımı içtim mi?" gibi tekrar eden sorulara her seferinde sakin bir cevap verir. Refakatçinin bıraktığı mesajları iletir. Akşam saatlerinde (gün batımı) daha sakin konuşur.
- **Refakatçi için:** Günün tek bakışta özeti, kanıtlı uyarılar, akşam raporu ve "Annem bugün nasıldı?" diye sorulabilen bir asistan.
- **Gizli takip yoktur.** Hasta kendi hafızasının sahibidir ve konumunun paylaşıldığını görür. Her veri türü için ayrı onay alınır.

Myosa teşhis koymaz ve tıbbi cihaz değildir. Yaptığı iş değişimi izlemek ve gözlem raporu hazırlamaktır.

## Ekran görüntüleri

| Hasta: ana ekran | Hasta: "Ben ne yapıyordum?" | Hasta: gece "İyi misin?" | Hasta: yardım çağrıldı |
|---|---|---|---|
| ![](assets/screenshots/hasta-ana-ekran.png) | ![](assets/screenshots/hasta-hatirlatma.png) | ![](assets/screenshots/hasta-iyi-misin.png) | ![](assets/screenshots/hasta-yardim-cagrildi.png) |

| Refakatçi: acil bildirim | Refakatçi: uyarılar | Refakatçi: harita | Refakatçi: "Bugün nasıldı?" |
|---|---|---|---|
| ![](assets/screenshots/refakatci-acil-bildirim.png) | ![](assets/screenshots/refakatci-uyarilar.png) | ![](assets/screenshots/refakatci-harita.png) | ![](assets/screenshots/refakatci-sor.png) |

## Mimari

```
 MOBİL UYGULAMA + BACKEND                           YAPAY ZEKÂ SERVİSİ
 ┌──────────────────────────────────────┐          ┌──────────────────────────────┐
 │ Flutter uygulaması                    │          │ FastAPI                      │
 │   ├─ Hasta rolü                       │─ /chat ─▶│  ├─ Yönlendirici             │
 │   └─ Refakatçi rolü                   │          │  ├─ Ajanlar                  │
 │                                       │          │  ├─ MCP sunucuları           │
 │ Supabase                              │          │  ├─ Takma ad katmanı         │
 │   ├─ Postgres + pgvector + RLS        │─/events─▶│  └─ Muse Glimmer bağlantısı  │
 │   ├─ Auth, Storage, Realtime          │          └──────────────┬───────────────┘
 │   ├─ Kural motoru (SQL fonksiyonları) │                         │
 │   ├─ Zamanlayıcı (pg_cron)            │◀── tablolara yazar ─────┘
 │   └─ Edge Function: push gönderici    │
 └──────────────────────────────────────┘
```

- **Hayati kararlar koddadır, modelde değil.** Acil durum, güvenli bölge, çift doz ve bildirim sınırı kuralları Postgres'te deterministik olarak çalışır. Yapay zekâ servisi çökse bile bu kurallar işlemeye devam eder. Yapay zekâ kırmızı seviye bildirim yazamaz.
- **Yapay zekâ servisi telefona doğrudan bağlanmaz.** Yalnızca `/chat` isteklerine cevap verir ve `/events` olaylarının sonucunu veritabanına yazar. Bildirim göndermek ve acil durum zincirini yürütmek backend'in işidir.
- **Ham ses kaydı saklanmaz.** Konuşma cihazda yazıya dökülür, sunucuya yalnızca metin gider.

Ayrıntılar için `docs/ARCHITECTURE.md` (mobil + backend; şimdilik repoda değil, ekip içinde paylaşılıyor) ve [`ai/docs/mcp_tasarim.md`](ai/docs/mcp_tasarim.md) (yapay zekâ servisi) dosyalarına bakın.

### Teknoloji yığını

| Katman | Teknoloji |
|---|---|
| Mobil | Flutter (Android öncelikli), Riverpod 3, go_router, cihazda STT/TTS (`tr_TR`), flutter_map + OpenStreetMap |
| Backend | Supabase: Postgres, pgvector, RLS, Auth, Storage, Realtime, `pg_cron`, `pg_net`, Edge Functions |
| Bildirim | Supabase Realtime + `flutter_local_notifications` (FCM yok) |
| Yapay zekâ | Python, FastAPI, OpenAI Agents SDK, MCP sunucuları, Meta Muse Glimmer 30B (OpenRouter üzerinden) |

## Repo yapısı

```
├─ app/          → Flutter uygulaması
├─ supabase/     → migration'lar (şema, RLS, kural motoru, cron), Edge Function, seed
├─ ai/           → Yapay zekâ servisi (FastAPI, ajanlar, MCP sunucuları)
└─ scripts/      → sahte AI servisi (scripts/mock_ai)
```

AI servisinin uç noktaları (`/chat`, `/events`) [ai/docs/api.md](ai/docs/api.md) içinde anlatılır.

## Çalıştırma

### Yapay zekâ servisi

```bash
cd ai
python -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # LLM_API_KEY değerini doldurun

# API anahtarı yoksa sahte LLM ile (ayrı terminalde):
.venv/bin/python -m myosa.ajanlar.fake_llm --port 8799
LLM_BASE_URL=http://127.0.0.1:8799/v1 .venv/bin/uvicorn myosa.service.app:app --port 8000
```

Uç noktaların açıklaması [`ai/docs/api.md`](ai/docs/api.md) dosyasındadır.

### Supabase

Demo bulut projesinde çalışır. Yeni bir projeye kurmak için `supabase/migrations/` altındaki dosyaları sırayla uygulayın, ardından `supabase/seed.sql` ile sentetik veriyi yükleyin (dosyanın başındaki `myosa.demo_sifre` ayarını değiştirin):

```bash
supabase link --project-ref <proje-ref>
supabase db push
psql "$DATABASE_URL" -f supabase/seed.sql
```

Kural motoru `pg_cron` ile her dakika (acil zinciri her 15 saniye) çalışır. AI servisi tanımlı değilse mesaj iletimi, sarı uyarılar ve akşam raporu deterministik yedeklerle yürür.

### Mobil uygulama

```bash
cp app/dart_defines.example.json app/dart_defines.json   # değerleri doldurun (git'e girmez)
python3 scripts/mock_ai/server.py                        # gerçek AI servisi yerine (isteğe bağlı)
adb reverse tcp:8787 tcp:8787                            # telefon mock'a 127.0.0.1 üzerinden ulaşır
cd app && flutter run --dart-define-from-file=dart_defines.json
```

| Değer | Açıklama |
|---|---|
| `SUPABASE_URL` | Supabase proje adresi |
| `SUPABASE_PUBLISHABLE_KEY` | Yayın (publishable) anahtarı; uygulamadaki tek anahtar |
| `AI_BASE_URL` | AI servisi adresi; boşsa sohbet kapalı, kurallar yine çalışır |
| `KONUM_TAKIBI` | `true` ise hasta cihazı gerçek GPS gönderir; demoda konum panelden simüle edilir |

### Sunucuya kurulum (Render, ücretsiz)

Kökteki [`render.yaml`](render.yaml) iki servisi tanımlar: `myosa-ai` (gerçek AI servisi) ve `myosa-mock-ai` (yedek). Render panelinde **New → Blueprint** ile repoyu seçin; gizli değerler kurulumda panelden sorulur:

| Servis | Değerler |
|---|---|
| `myosa-ai` | `LLM_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_PUBLISHABLE_KEY`, `MYOSA_SHARED_SECRET` |
| `myosa-mock-ai` | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` |

Ardından uygulamadaki `AI_BASE_URL` değerini servisin `https://….onrender.com` adresi yapın; telefon kabloya gerek duymadan ulaşır. Ücretsiz servis 15 dakika boşta kalınca uyur ve yaklaşık bir dakikada uyanır; uygulama oturum açılınca servisi kendisi uyandırır. Sunumdan birkaç dakika önce adresi tarayıcıda açmak da yeter.

Gerçek AI servisi `/events` olaylarını işlemeye hazır olduğunda kural motoruna adresini verin. Bu ayar yapılınca mesaj iletimi, akşam raporu ve bağlam gerektiren uyarılar AI servisine devredilir; mock'un adresini buraya **yazmayın**:

```sql
insert into private.ayarlar (anahtar, deger) values
  ('ai_base_url', 'https://myosa-ai.onrender.com'),
  ('ai_shared_secret', '<MYOSA_SHARED_SECRET ile aynı>')
on conflict (anahtar) do update set deger = excluded.deger;
```

Uygulama katmanlı MVVM ile yazıldı: `data/services` (dış dünya) → `data/repositories` (domain modelleri) → `ui/features/*/view_models` (Riverpod Notifier'lar) → `views`. Arayüz değişirken mantık katmanına dokunmak gerekmez.

### Demo

Demo tamamen sentetik veriyle çalışır. Hasta "Ayşe Yılmaz, 74, emekli terzi, hafif-orta evre", refakatçisi oğlu Ahmet. Refakatçi uygulamasındaki demo panelinden (Daha fazla → Demo paneli) konum taşınabilir, saat ileri alınabilir, senaryolar tetiklenebilir ve demo sıfırlanabilir. Demo hesapları: `ayse@myosa.demo` (hasta), `ahmet@myosa.demo` ve `zeynep@myosa.demo` (refakatçiler).

## Model Usage

**Ana model: Meta Muse Glimmer 30B** (`meta/muse-glimmer-30b`), OpenRouter üzerinden OpenAI uyumlu Chat Completions API ile çağrılır (`ai/myosa/common/config.py`, `ai/myosa/ajanlar/llm.py`). Ajanlar OpenAI Agents SDK ile kurulur; model `LLM_MODEL` / `LLM_BASE_URL` ortam değişkenleriyle değiştirilebilir. Glimmer'da düşünme kapatılamadığı için gecikmeyi düşürmek adına `reasoning_effort` en düşük seviyeye (`low`) çekilir.

Glimmer ürünün merkezinde dört ajan olarak çalışır:

| Ajan | Ne yapar | Teknik |
|---|---|---|
| **Hasta ajanı** | Hastayla sesli/yazılı sohbet eder; "Ben ne yapıyordum?", "İlacımı içtim mi?" gibi tekrar eden sorulara hastanın **kendi sözünü** geri vererek cevap verir ("Eczaneye gidecektin, 10:40'ta çıkacağını söylemiştin."). | Tool calling: takvim, ilaç durumu, son eylem, konum, hafıza araması |
| **Çıkarım ajanı** | Hastanın her cümlesinden eylem, kişi, zaman ve duyguyu çıkarır; kişisel hafızaya yazar. Hastanın cevabını bekletmez, paralel çalışır. | Yapılandırılmış JSON çıktı |
| **Refakatçi ajanı** | "Annem bugün nasıldı?" sorusuna günün kayıtlarından, ilaç ve konum verisinden Markdown özet çıkarır; teşhis dili kullanmaz. | Tool calling + retrieval |
| **Yönlendirici** | Girdinin hangi ajana gideceğine ve aciliyetine karar verir. | Pydantic şemasıyla yapılandırılmış çıktı; bozuk çıktıda kural tabanlı yedek |

**Araçlar (tool calling):** Ajanlar 9 MCP tarzı araç sunucusundaki ~30 aracı çağırır (`ai/myosa/mcp_servers/`): `bakim` (takvim, ilaç, `get_current_activity`), `hafiza` (`search_memories`, `get_person_context`), `konum` (güvenli bölge, eve rota), `analiz` (günlük değişim ve risk penceresi), `rapor`, `bildirim`, `giyilebilir`, `kocluk`, `arastirma`.

**Retrieval:** Hastanın geçmiş sözleri ve kişiler vektör aramasıyla bulunur (`search_memories`); demo için bağımlılıksız bir hashing-trick gömmesi kullanılır (`ai/myosa/common/embedding.py`).

**Güvenlik sınırları (model dışı, deterministik):**
- Acil durum, güvenli bölge, çift doz ve bildirim sınırı kuralları Postgres'te çalışır; AI servisi çökse bile devam eder. AI `kırmızı` bildirim yazamaz.
- Acil anahtar kelimeler ("kayboldum", "düştüm"…) LLM'e gitmeden acil zincirini başlatır.
- Modelin araç çağrısını metin olarak sızdırması yakalanır ve cevap yeniden üretilir; teşhis dili cevaptan temizlenir.
- Konuşma cihazda yazıya dökülür (`speech_to_text`); sunucuya ham ses değil yalnızca metin gider.

**Muse Image:** Sunumdaki anı görselleri Meta Muse Image ile üretildi.

Testler sahte bir LLM (`ai/myosa/ajanlar/fake_llm.py`) ile API anahtarı olmadan çalışır.

## Lisans

[Apache License 2.0](LICENSE)
