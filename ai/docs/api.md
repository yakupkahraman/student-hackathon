# Myosa AI servisi: API sözleşmesi (frontend için)

Bu servis frontend'in konuştuğu **AI katmanıdır** (backend değil). Başlatma:

```
cd ai
# 1) API anahtarı yoksa sahte LLM'i aç (ayrı terminal):
.venv/bin/python -m myosa.ajanlar.fake_llm --port 8799
# 2) Servisi aç:
LLM_BASE_URL=http://127.0.0.1:8799/v1 .venv/bin/uvicorn myosa.service.app:app --port 8000
```
Gerçek model için `.env` içine `LLM_API_KEY=...` yazın (LLM_BASE_URL varsayılan Together AI). Demo saati için `REFAKAT_NOW=2026-12-05T16:45:00`. Otomatik döngü için `REFAKAT_SCHEDULER=1` (15 dk'da bir gözetim, 20:30'da akşam raporu).

**Not:** `patient_id` şimdilik istek gövdesinde / sorguda gelir. Backend kimlik doğrulaması eklenince oturumdan alınacak. Bilinmeyen hasta için `404` döner.

## POST /chat/patient — hastayla sohbet
İstek:
```json
{"patient_id": "p-ayse", "text": "İlacımı içtim mi?", "conversation_id": "opsiyonel"}
```
Cevap:
```json
{"cevap": "Evet, ilacını bugün 09:00 dozunda içtin.", "ajan": "hasta", "conversation_id": "conv-1a2b3c4d",
 "router": {"ajan": "hasta", "niyet": "ilac sorusu", "aciliyet": "dusuk", "gerekce": "...", "kaynak": "model"},
 "tool_calls": ["get_medication_status"], "cikarim_tool_calls": ["log_recall"]}
```
`cevap` sesli okunacak metindir. Aynı konuşmayı sürdürmek için dönen `conversation_id`'yi tekrar gönderin.

## POST /chat/caregiver — bakım verenin sorusu
İstek: `{"patient_id": "p-ayse", "text": "Annem akşamları neden huzursuz?"}`
Cevap: `{"cevap": "...", "ajan": "bakim_veren", "conversation_id": "...", "router": {...}, "tool_calls": ["get_hourly_pattern", "get_strategy_scores", "search_guidance"]}`

## POST /events/sensor — saat/konum olayı
İstek (alanlar opsiyonel):
```json
{"patient_id": "p-ayse", "event": {"ts": "2026-12-05T16:45:00", "heart_rate": 108, "steps": 40, "lat": 41.05, "lon": 28.99}}
```
Cevap: `{"saklanan": ["vitals"], "kural": {"events": [...], "notifications": [...], "needs_agent": true}, "ajan_calisti": true, "ozet": "...", "tool_calls": [...], "bildirimler": [...]}`
Acil durumlar (çok yüksek nabız, güvenli bölge dışı) kural motoru tarafından anında bildirilir; huzursuzluk işareti varsa gözetim ajanı da çalışır.

## POST /surveillance/run — gözetimi elle çalıştır
İstek: `{"patient_id": "p-ayse"}`
Cevap: `{"ozet": "...", "tool_calls": [...], "kural": {...}, "bildirimler": [{"audience": "family", "level": "info", "message": "...", ...}]}`

## POST /reports/daily — akşam raporu
İstek: `{"patient_id": "p-ayse"}`
Cevap: `{"ok": true, "rapor": {...rapor JSON...}, "ozet": "...", "tool_calls": ["create_daily_family_report"]}`

## GET /review-queue?patient_id=p-ayse — "Annenizin anlattıkları" onay kuyruğu
Cevap: hafıza sunucusunun `list_pending` sonucu (`{"ok": true, ...bekleyen anılar, çelişkiler ayrı işaretli}`).

## POST /review-queue/{memory_id} — onayla / reddet
İstek: `{"patient_id": "p-ayse", "decision": "approve", "note": "opsiyonel"}` (`decision`: `approve` | `reject`)
Cevap: `{"ok": true, ...}`

## GET /notifications?patient_id=p-ayse&audience=family&limit=50
Cevap: `{"bildirimler": [{"id": "...", "ts": "...", "audience": "family|patient", "level": "info|warning|emergency", "message": "...", "sent_by": "gozetim|kural|...", "status": "sent|suppressed"}]}`
Hasta ekranı `audience=patient` bildirimlerini sesli okur; aile ekranı `audience=family` gösterir (`suppressed` olanlar gizlenmeli).

## GET /health
`{"ok": true, "sunucular": ["hafiza", "bakim", ...]}`: hazır olan MCP sunucuları.
