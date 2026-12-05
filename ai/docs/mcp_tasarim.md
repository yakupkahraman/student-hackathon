# Myosa MCP tasarımı

Bu belge AI tarafındaki tüm MCP sunucularının ortak sözleşmesidir. Kod `ai/myosa/` altındadır.

## Ortak kurallar (hepsi zorunlu)
- Kalıp: `myosa/common/server_base.py` içindeki `RefakatServer`. Her sunucu `myosa/mcp_servers/<ad>/server.py` dosyasında, `srv = RefakatServer("<ad>")`, araçlar `@srv.tool()` (okuma) veya `@srv.tool(write=True)` (yazma, denetim kaydı bırakır), en altta `if __name__ == "__main__": srv.run()`.
- **`patient_id` hiçbir aracın parametresi değildir.** `session.current().patient_id` kullanılır. Saat için her zaman `session.now()` / `session.today()` (demo saati `REFAKAT_NOW`).
- Veritabanı: `myosa/common/db.py` (`db.query`, `db.one`, `db.insert`, `db.execute`). Şema: `myosa/data/schema.sql`. Şemaya kolon eklemek gerekiyorsa kendin ekleme; raporunda belirt.
- Dönüşler: `errors.ok(**veri)` veya `errors.err(kod, mesaj, **ek)`. Kodlar: `not_found`, `ambiguous` (aday listesiyle), `already_taken`, `forbidden`, `insufficient_data`, `invalid`, `rate_limited`.
- Docstring'ler **Türkçe ve kısa**: model aracı buna bakarak seçer. Parametreler basit tipler (str, int, float, bool, list[str]).
- Kritik kurallar sunucuda uygulanır, ajana bırakılmaz (çift doz, acil bildirim, bildirim sınırı).
- Her araç düz fonksiyon olarak da çağrılabilir; testler önce doğrudan çağırır, en az bir test `tests/helpers.py::stdio_server` ile gerçek stdio üzerinden çağırır.
- Testler `tests/test_<sunucu>.py`, `conftest.py` fixture'ları otomatik: geçici DB, hasta `p-ayse`, saat `2026-12-05T16:45:00`, rol `sistem`. Rol testleri için `as_role("hasta")`.

## Sunucular ve araçlar

### hafiza (çekirdek)
| Araç | Ne yapar |
|---|---|
| `find_person(name)` | Ada/ilişkiye göre kişi bulur. Birden çok eşleşme → `ambiguous` + adaylar. Yok → `not_found`. |
| `get_person_context(person_id)` | Kişi + onaylı son anıları (en yeni 5). |
| `search_memories(query, limit=5)` | Onaylı anılarda embedding ile arama (`common/embedding.py`). |
| `propose_memory(content, kind="event", person_name=None, place_name=None, occurred_at=None)` | Hastadan gelen bilgi `pending` olarak girer. Onaylı bir kayıtla çelişirse `conflict` olarak işaretlenir, üzerine yazılmaz. Yeni kişi adı → `persons` içine `status='pending'` kişi. |
| `list_pending()` | Aile onay kuyruğu ("Annenizin anlattıkları"), çelişkiler ayrı işaretli. |
| `review_memory(memory_id, decision, note=None)` | decision: `approve` / `reject` / `supersede`. |
| `log_recall(topic, outcome, detail=None)` | outcome: `remembered` / `forgot` / `repeated_question` / `confused`. |
| `get_forgetting_log(date=None)` | O günün unutulanları, tekrar eden sorular (sayılarıyla), hatırlananlar. |

### bakim (çekirdek)
| `get_today_schedule()` | Bugünün ilaçları (alındı/alınmadı) + rutinler, saat sırasıyla. |
| `get_current_activity()` | Şu an ve sıradaki rutin ("Ne yapıyordum?"). |
| `get_medication_status(name=None)` | "İlacımı içtim mi?": her doz için alındı mı, ne zaman. |
| `log_medication_taken(medication_name, dose_time=None)` | **Çift doz engeli**: aynı doz bugün alınmışsa `already_taken`. Dozun penceresi (`window_minutes`) dışında ise `invalid`. |
| `record_observation(kind, severity=1, note=None)` | Gözlem kaydı. |

### bildirim (çekirdek)
| `speak_to_patient(message, calm_mode=False)` | Hastaya söylenecek cümle (frontend sesli okur). |
| `notify_family(message, level="info")` | level: info / warning / emergency. **emergency sadece `kural` rolü**; ajan en fazla warning. **Bildirim sınırı**: aile için son 60 dk içinde en fazla 3 info/warning; fazlası `status='suppressed'` + `rate_limited`. |
| `schedule_reminder(kind, message, at_time, fixed=False)` | Hatırlatma kurar. medication/meal türleri her zaman fixed; aynı saatte aynı türden varsa tekrar kurmaz. |
| `list_notifications(since=None)` | Son bildirimler (servis ve testler için). |

### analiz (çekirdek, sadece okur)
| `get_baseline(days=21)` | Son N günün günlük ortalamaları: huzursuzluk sayısı, tekrar eden soru, nabız, adım, uyku. 7 günden az veri → genel varsayımlar + `kaynak: "genel_varsayim"`. |
| `get_hourly_pattern(days=21)` | Saat başına huzursuzluk sıklığı (observations agitation + repeat_question + recall_events). |
| `get_risk_window()` | Akşam penceresi: `{baslangic, bitis, kaynak, guven}`; <7 gün → 16:00–20:00 genel varsayım. |
| `detect_changes()` | Bugün kişisel normalden sapmalar (tekrar eden soru, nabız, uyku, huzursuzluk) z-skoru ile; `{alan, bugun, normal, yorum}` listesi. |
| `get_good_window()` | Hatırlatma için iyi saatler: skor = cevap oranı × (1 − huzursuzluk olasılığı). |
| `get_daily_cognition(date=None)` | Günlük hafıza göstergesi: hatırlama oranı, tekrar eden soru sayısı, 7 günlük ortalamayla kıyas. |
| `get_current_risk()` | Şu anki risk (0–1) ve gerekçeler: risk penceresine yakınlık, bugünkü sapmalar, son nabız. |

### giyilebilir (yeni)
| `get_heart_rate(minutes=60)` | Son ölçümler + ortalama + kişisel dinlenme nabzına göre yükselme. |
| `get_vitals_summary(date=None)` | Günlük nabız min/ort/maks, adım. |
| `get_sleep(date=None)` | Uyku süresi, uyanma sayısı. |
| `get_activity(date=None)` | Saatlik adım. |
Veri `vitals`, `sleep_sessions` tablosundan; demo için `myosa/data/wearable_sim.py` doldurur.

### konum (yeni)
| `get_current_location()` | Son konum + evden uzaklık (metre, haversine). |
| `check_safe_zone()` | Güvenli bölgede mi; değilse ne kadar dışarıda, ne zamandır. |
| `get_route_home()` | Eve dönüş için kısa, sakin, adım adım tarif (yön + mesafe; harita API yok, basit pusula yönü). |
| `get_location_events(date=None)` | Gün içinde güvenli bölgeden çıkış/dönüş olayları. |

### kocluk (yeni)
| `search_guidance(query, limit=3)` | Güvenilir rehber metinlerinde arama (`guidance` tablosu; kaynaklar alz.org, NIA, DICE). |
| `get_strategy_scores()` | Bu hastada denenen yöntemlerin başarı oranı; en iyisi önce. Az denenmiş bir yöntemi `dene_bunu` olarak da önerir (keşif). |
| `record_strategy_outcome(strategy_name, worked=None, note=None)` | Yöntem denendi / işe yaradı mı. |
| `get_dice_template()` | DICE adımları (Describe, Investigate, Create, Evaluate) Türkçe şablon. |

### rapor (yeni)
| `create_daily_family_report(date=None)` | Akşam raporu (JSON): ne unuttu, tekrar eden sorular, ruh hali/huzursuzluk, ilaçlar, nabız/uyku, konum olayları, onay bekleyen anılar, yarın için 1–2 öneri. `reports` tablosuna kaydeder. |
| `create_weekly_report()` | Haftalık eğilim. |
| `create_doctor_summary(days=14)` | Doktora gidecek tıbbi dilde olmayan, gözleme dayalı özet. Teşhis yok. |
| `get_report(report_id)` |

### arastirma (vizyon)
| `export_anonymized_cohort()` | Sadece `research_consent.consent=1` hastalar; kimlik yok, yaş 5'lik aralık, k≥5 değilse grup gizlenir. |
| `cluster_patients(k=3)` | Basit k-means (saf Python): özellikler = akşam huzursuzluğu, kaybolma olayı, hafıza kaybı oranı, uyku. Gruplara Türkçe ad: "akşam ağırlıklı", "kaybolma eğilimli", "hafıza ağırlıklı". |
| `get_cohort_insights()` | Grup başına özet ve hangi stratejilerin işe yaradığı. |

### algi (vakit kalırsa)
| `identify_person(image_ref)` | Demo: `persons.photo_ref` eşleşmesi; güven düşükse "Emin değilim". |

## Roller
`myosa/common/permissions.py` tek kaynaktır. Ajanlar tool_filter ile sadece izinli araçları görür; sunucu da ikinci kez kontrol eder.
