# Myosa AI servisi: API sözleşmesi

Bu servis uygulamanın (Flutter) ve Supabase'in konuştuğu **AI katmanıdır**. Kod `ai/myosa/service/` altındadır.
Veri tek kaynaktan, Supabase'den gelir; servis hasta kimliğini **JWT'den** bulur, istekte `patient_id` yoktur.

Çalıştırma:
```
cd ai
.venv/bin/python -m myosa.ajanlar.fake_llm --port 8799          # API anahtarı yoksa sahte LLM (ayrı terminal)
LLM_BASE_URL=http://127.0.0.1:8799/v1 .venv/bin/uvicorn myosa.service.app:app --port 8000
```

## POST /chat
Başlık: `Authorization: Bearer <kullanıcının Supabase JWT'si>`

İstek:
```json
{"rol": "hasta", "metin": "İlacımı içtim mi?", "istemci_zamani": "2026-12-05T10:45:00+03:00", "konusma_id": null}
```
- `rol`: `hasta` | `refakatci`. `istemci_zamani` ve `konusma_id` opsiyonel; aynı konuşmayı sürdürmek için dönen `konusma_id` tekrar gönderilir.

Cevap:
```json
{"konusma_id": "…", "konusma_metni": "Evet, sabah ilacını içtin (saat 09:05).", "ekran_metni": "…",
 "kaynaklar": ["<kayitlar.id>"], "eylemler": [{"tip": "ara", "kisi_adi": "Ahmet", "telefon": "+905550000002"}]}
```
- `konusma_metni` sesli okunur; `ekran_metni` ekranda gösterilir (aynı metin olabilir).
- `kaynaklar`: hasta konuşmasından yazılan `kayitlar` satırının id'si. Refakatçi konuşmaları kayda yazılmaz (`[]`).
- `eylemler`: `{"tip":"ara","kisi_adi","telefon"}` ve `{"tip":"acil_basladi"}`.

Akış (hasta):
1. **Acil ifade** (düştüm, kayboldum, yardım et, imdat, neredeyim bilmiyorum): LLM'e gitmeden acil zinciri başlar (`acil_olaylari`, tetikleyici `ai`), sakinleştirici kısa cevap ve `acil_basladi` eylemi döner.
2. Hasta ajanı çalışır (araçlar: kişi, ilaç, program, konum). "İçtim" denince ilaç kaydı kullanıcının JWT'siyle yapılır; çift doz engellenir.
3. "Ahmet'i ara", "oğlumla konuşmak istiyorum": refakatçi listesinden ad ya da yakınlıkla kişi seçilir (eşleşme yoksa ilk refakatçi), `ara` eylemi eklenir.
4. Her hasta konuşması `kayitlar`'a yazılır. `yapilandirilmis`: `yer_beyani` (güvenli bölge adı), `tekrar_eden_soru` (bool), `eylem` ("çaydanlığı ocağa koydu"), `cevap`, `konusma_id`.

Hata kodları: `401` JWT yok/geçersiz, `403` kullanıcıya bağlı hasta yok, `422` geçersiz gövde, `502` Supabase hatası. Gövde: `{"hata": "..."}`.

## POST /events
Supabase `pg_net`/`pg_cron` çağırır. Başlık: `X-Myosa-Secret: <MYOSA_SHARED_SECRET>` (yanlış ya da ayarsız: `401`; tek istisna SQLite + `MYOSA_DEV_AUTH=1`).
Servis hemen `202` döner, iş arka planda yapılır; hatalar loglanır.

Gövde: `{"tip": "...", "hasta_id": "uuid", "zaman": "ISO", "veri": {...}}`

| tip / veri | Yapılan |
|---|---|
| `zamanlayici` / `{"is":"aksam_raporu"}` | `rapor.builder.aksam_raporu_yaz()` (günde bir rapor, `icerik.tarih`) |
| `zamanlayici` / `{"is":"sinyal_tarama"}` | Refakatçi mesajlarını teslim eder, bekleyen hatırlatmaları teslim eder, kural motorunu çalıştırır; risk penceresindeyse ya da `needs_agent` ise gözetim ajanı (sarı/turuncu bildirim, hasta çıktısı) |
| `zamanlayici` / `{"is":"sohbet_daveti_planla"}` | Sessiz saat dışında, son 2 saatte davet yoksa ve saat iyiyse `sohbet_daveti` çıktısı yazar (LLM yok) |
| `kural_sinyali` / `{"sinyal":"beyan_konum_uyusmazligi","kanit":{...}}` | Sarı `ai` bildirimi |
| `kural_sinyali` / `plansiz_cikis` | Hastaya `yol_tarifi` çıktısı (bildirim yok) |
| `kural_sinyali` / `kacirilan_davet` | Yalnızca log |
| `veri_degisti` / `{"tablo":"refakatci_mesajlari"}` | Mesaj hemen teslim edilir (`hasta_ciktilari` + `durum='iletildi'`) |
| `veri_degisti` / `{"tablo":"notlar","kayit_id":...}` | Not, onaylı anı olarak `ai.memories`'e eklenir (`source='refakatci'`) |
| `veri_degisti` / diğerleri | Denetim kaydı |

Kırmızı bildirimi yalnızca kural motoru üretir; AI üretemez ve acil durumu durdurmaz.

## GET /health
`{"ok": true, "arac_modu": "ici", "sunucular": ["hafiza", "bakim", ...]}`. `sunucular`: çalıştırılabilen araç sunucuları.

## Araç modu
`MYOSA_ARAC_MODU=ici` (varsayılan): araçlar servis sürecinde çalışır (Render free 512 MB için; stdio sunucusu başına ~67 MB tasarruf).
`surec`: her sunucu ayrı stdio süreci. Araç adları ve izin tablosu (`common/permissions.py`) iki modda aynıdır.

## Geliştirme uçları (varsayılan KAPALI)
`MYOSA_DEV_ENDPOINTS=1` iken açılır; kimlik doğrulamaz, `patient_id` alır: `POST /chat/patient`, `POST /chat/caregiver`,
`POST /events/sensor`, `POST /surveillance/run`, `POST /reports/daily`, `GET /review-queue`, `POST /review-queue/{id}`,
`GET /notifications?patient_id=`. Üretimde açmayın.

## Ortam değişkenleri
| Değişken | Anlamı |
|---|---|
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | İkisi de varsa Supabase backend (aksi halde yerel SQLite) |
| `SUPABASE_PUBLISHABLE_KEY` | JWT doğrulama ve kullanıcı RPC'leri için |
| `MYOSA_DB_BACKEND` | `supabase` \| `sqlite` zorlar |
| `MYOSA_SHARED_SECRET` | `/events` için paylaşılan gizli anahtar (Supabase `ai_shared_secret` ile aynı) |
| `MYOSA_ARAC_MODU` | `ici` (varsayılan) \| `surec` |
| `MYOSA_DEV_AUTH` | `1`: SQLite'ta `Bearer dev:<user_id>` kabul edilir; secret ayarsızken `/events` açılır |
| `MYOSA_DEV_ENDPOINTS` | `1`: eski geliştirme uçları açılır |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_TIMEOUT` | Model (varsayılan OpenRouter, `meta/muse-glimmer-30b`; sahte LLM için `http://127.0.0.1:8799/v1`) |
| `REFAKAT_REASONING_EFFORT` | Model akıl yürütme düzeyi (varsayılan `low`; Glimmer'da kapatılamaz, `low` en hızlısı) |
| `REFAKAT_NOW` | Demo için sabit saat (ISO) |
| `REFAKAT_DB_PATH` | SQLite dosyası |
| `REFAKAT_SCHEDULER` | `1`: yerel zamanlayıcı (yalnızca SQLite; Supabase'de olaylar `pg_cron`'dan gelir) |
