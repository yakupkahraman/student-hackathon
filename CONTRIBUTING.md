# Katkı rehberi

Proje kuralları [`AGENTS.md`](AGENTS.md) dosyasındadır; bu dosya kurulum ve iş akışını anlatır.

## Kurulum

1. Flutter 3.50+ ve Android SDK.
2. `cp app/dart_defines.example.json app/dart_defines.json` ve değerleri doldurun. Bu dosya git'e girmez.
3. `cd app && flutter pub get`
4. İsteğe bağlı sahte AI servisi: `python3 scripts/mock_ai/server.py` ve telefon için `adb reverse tcp:8787 tcp:8787`.
5. `flutter run --dart-define-from-file=dart_defines.json`

Ayrıntılar için [`README.md`](README.md) içindeki "Çalıştırma" bölümüne bakın.

## İş akışı

- `main` dalına doğrudan push yok; her iş kendi dalında ve pull request ile gelir.
- `ai/` klasörü yapay zekâ servisine aittir; o ekiple konuşmadan değiştirmeyin.
- Şema değişikliği yeni bir dosya olarak `supabase/migrations/` altına eklenir; uygulanmış migration düzenlenmez.
- Kullanıcıya görünen metin `app/lib/ui/core/l10n/app_tr.arb` dosyasına eklenir, ardından `flutter gen-l10n`.

## Göndermeden önce

```bash
cd app
dart format lib test
flutter analyze
flutter test
```

Üçü de temiz olmalı.

## Commit mesajları

Kısa, emir kipinde ve Türkçe: `Hasta ekranına ilaç teyidi ekle`. Gerekirse boş satırdan sonra nedenini açıklayın.
