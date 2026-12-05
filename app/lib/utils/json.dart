/// PostgREST'ten gelen değerleri Dart tiplerine çeviren küçük yardımcılar.
typedef Json = Map<String, dynamic>;

DateTime parseZaman(Object? value) => DateTime.parse(value as String).toLocal();

DateTime? parseZamanOrNull(Object? value) =>
    value == null ? null : parseZaman(value);

/// Postgres `interval` (IntervalStyle=postgres): "01:30:00", "1 day 02:00:00", "-00:30:00".
Duration parseInterval(Object? value) {
  if (value == null) return Duration.zero;
  final text = (value as String).trim();
  if (text.isEmpty) return Duration.zero;

  var gun = 0;
  var saatKismi = text;
  final gunEslesme = RegExp(r'^(-?\d+) days?\s*(.*)$').firstMatch(text);
  if (gunEslesme != null) {
    gun = int.parse(gunEslesme.group(1)!);
    saatKismi = gunEslesme.group(2)!;
  }
  if (saatKismi.isEmpty) return Duration(days: gun);

  final negatif = saatKismi.startsWith('-');
  final parcalar = saatKismi.replaceFirst('-', '').split(':');
  final saat = int.parse(parcalar[0]);
  final dakika = parcalar.length > 1 ? int.parse(parcalar[1]) : 0;
  final saniye = parcalar.length > 2 ? double.parse(parcalar[2]) : 0.0;
  final sure = Duration(
    hours: saat,
    minutes: dakika,
    milliseconds: (saniye * 1000).round(),
  );
  return Duration(days: gun) + (negatif ? -sure : sure);
}

Json parseJson(Object? value) =>
    value == null ? const {} : Map<String, dynamic>.from(value as Map);
