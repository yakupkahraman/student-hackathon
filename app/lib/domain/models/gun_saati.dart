/// Postgres `time` değeri (ör. ilaç saati "09:00:00").
class GunSaati implements Comparable<GunSaati> {
  const GunSaati(this.saat, this.dakika);

  factory GunSaati.parse(String value) {
    final parcalar = value.split(':');
    return GunSaati(int.parse(parcalar[0]), int.parse(parcalar[1]));
  }

  factory GunSaati.of(DateTime zaman) => GunSaati(zaman.hour, zaman.minute);

  final int saat;
  final int dakika;

  int get toplamDakika => saat * 60 + dakika;

  /// Verilen günün bu saatine denk gelen an.
  DateTime gunde(DateTime gun) =>
      DateTime(gun.year, gun.month, gun.day, saat, dakika);

  String get metin =>
      '${saat.toString().padLeft(2, '0')}:${dakika.toString().padLeft(2, '0')}';

  String get sqlMetni => '$metin:00';

  @override
  int compareTo(GunSaati other) => toplamDakika.compareTo(other.toplamDakika);

  @override
  bool operator ==(Object other) =>
      other is GunSaati && other.saat == saat && other.dakika == dakika;

  @override
  int get hashCode => Object.hash(saat, dakika);

  @override
  String toString() => metin;
}
