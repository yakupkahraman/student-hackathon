# AGENTS.md

Myosa projesinin kuralları. Mimari kaynak: `docs/ARCHITECTURE.md` (git'te değil, yerelde durur).

## Sahiplik

- `ai/` klasörü yapay zekâ servisidir ve başka bir ekip üyesine aittir. **Dokunma.**
- `docs/ARCHITECTURE.md` §5 (AI servisi API'si) ve §6 (veri modeli) iki tarafın ortak sözleşmesidir. Değiştirmeden önce sor.
- Proje adı **Myosa**. "Refakat" eski isimdir; yeni metin ve kodda kullanma. ("Refakatçi" bakım veren rolünün adıdır, geçerlidir.)

## Repo yapısı

| Klasör | İçerik |
|---|---|
| `app/` | Flutter uygulaması (Android öncelikli), hasta ve refakatçi rolleri |
| `supabase/migrations/` | Şema, RLS, kural motoru, `pg_cron` işleri |
| `supabase/seed.sql` | Sentetik demo verisi |
| `scripts/mock_ai/` | §5 sözleşmesine uyan sahte AI servisi |
| `ai/` | Yapay zekâ servisi (dokunma) |

## Ürün kuralları

1. **Gerçek hasta verisi yok.** Demo yalnızca sentetik veriyle çalışır.
2. **Gizli anahtar repo'ya girmez.** Uygulamada yalnızca Supabase yayın (publishable) anahtarı bulunur ve o da `--dart-define` ile verilir. `.env` dosyaları git'e girmez.
3. **Hayati kararlar backend'dedir.** Acil durum, güvenli bölge, çift doz ve bildirim sınırı kuralları Postgres'te deterministik çalışır; AI servisi çökse bile çalışmaya devam eder. AI `kirmizi` bildirim yazamaz.
4. **Ham ses kaydı saklanmaz.** Konuşma cihazda yazıya dökülür; sunucuya yalnızca metin gider.
5. **Teşhis dili yok.** "Değişimi izler", "gözlem raporu", "doktorunuza danışın" denir; "teşhis", "tarama", "tedavi" denmez.
6. **Hasta ekranının düzeni hiç değişmez.** Butonlar büyümez, yer değiştirmez; yalnızca içerik alanı değişir. Metin en az 18 pt, altyazı en az 24 pt.
7. **Durum asla yalnızca renkle anlatılmaz;** yanında metin ve ikon olur.
8. **Push bildirimi (FCM) yok.** Uyarılar Supabase Realtime ile gelir, `flutter_local_notifications` ile gösterilir.

## Flutter kuralları

- Material import'u: `package:material_ui/material_ui.dart` (Flutter 3.50+).
- State: Riverpod 3 (`flutter_riverpod`), kod üretimi yok. Yönlendirme: `go_router`.
- Paket eklerken sürüm yazma: `flutter pub add <paket>`. Paket eklemek için izin gerekmez.
- Renk, boşluk, yazı boyutu ve ikonlar yalnızca `lib/ui/core/theme/` altındaki token'lardan (`tokens.dart`, `myosa_icons.dart`) gelir. Widget içinde `Color(...)`, `Icons.*` veya sayısal boşluk yazma.
- Kullanıcıya görünen her metin `lib/ui/core/l10n/app_tr.arb` içindedir (ViewModel'de `l10nProvider`); kodda Türkçe metin sabiti yazma.
- Zaman için `DateTime.now()` değil, `clockProvider` kullan (demo panelinden saat ileri alınabilir).
- Mimari katmanlı MVVM (Flutter'ın önerdiği yapı). Bağımlılık yönü tek: view → view_model → repository → service.

| Klasör | İçerik |
|---|---|
| `config/` | `--dart-define` değerleri (`env.dart`), sabitler |
| `domain/models/` | Değişmez domain modelleri (`fromJson` burada) |
| `domain/use_cases/` | Birden çok ekranın paylaştığı mantık (anahtar kelime koruması, hasta arka plan görevleri) |
| `data/services/` | Dış dünya sarmalayıcıları: AI API, STT, TTS, konum, bildirim, telefon, pil |
| `data/repositories/` | Supabase satırlarını domain modeline çevirir; ViewModel veritabanını görmez |
| `di/` | Riverpod provider'ları (`providers.dart`) ve oturum akışları (`session.dart`) |
| `ui/features/<özellik>/view_models/` | Ekran durumu ve komutlar (Notifier); widget import etmez |
| `ui/features/<özellik>/views/` | Yalnızca çizim; mantık yok |
| `routing/` | `go_router`, rol tabanlı yönlendirme |

- View'lar repository ya da Supabase'i doğrudan çağırmaz. Arayüz yeniden tasarlanırken yalnızca `views/` değişmelidir.

## Bitirmeden önce

```bash
cd app
dart format lib test
flutter analyze
flutter test
```

Üçü de temiz olmalı. Doğrulamadığın şeyi doğrulanmış gibi raporlama.
