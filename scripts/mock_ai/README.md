# Sahte AI servisi

`docs/ARCHITECTURE.md` §5 sözleşmesine uyan, dil modeli içermeyen yerel servis. Gerçek AI servisi (`ai/`) hazır olana kadar uygulamayı uçtan uca denemek içindir.

```bash
python3 scripts/mock_ai/server.py          # 8787 portunda dinler
adb reverse tcp:8787 tcp:8787              # telefon 127.0.0.1:8787 üzerinden ulaşır
```

- Supabase adresi ve yayın anahtarı ortamdan (`SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`) ya da `app/dart_defines.json` dosyasından okunur.
- Veriyi isteği yapan kullanıcının JWT'siyle okur; RLS aynen geçerlidir.
- Anahtar kelimelerle cevap verir: ilaç, içtim, neredeyim, bugün/plan, ne yapıyordum, aile üyelerinin adları. Refakatçi için "Bugün nasıldı?".
- `/events` isteklerini `202` ile kabul eder ama işlemez; o işler kural motorunun deterministik yedekleriyle yürür.
