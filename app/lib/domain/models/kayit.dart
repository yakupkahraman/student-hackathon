import '../../utils/json.dart';
import 'bildirim.dart';

/// Hastanın bir konuşmasının kaydı (`kayitlar`, AI servisi yazar).
class Kayit {
  const Kayit({
    required this.id,
    required this.zaman,
    required this.transkript,
    this.yapilandirilmis = const {},
  });

  factory Kayit.fromJson(Json json) => Kayit(
    id: json['id'] as String,
    zaman: parseZaman(json['zaman']),
    transkript: json['transkript'] as String,
    yapilandirilmis: parseJson(json['yapilandirilmis']),
  );

  final String id;
  final DateTime zaman;
  final String transkript;
  final Json yapilandirilmis;

  bool get tekrarEdenSoru => yapilandirilmis['tekrar_eden_soru'] == true;
}

/// Akşam raporu ya da haftalık doktor özeti.
class Rapor {
  const Rapor({
    required this.id,
    required this.tur,
    required this.aralikBas,
    required this.aralikBit,
    required this.icerik,
    required this.olusturuldu,
  });

  factory Rapor.fromJson(Json json) => Rapor(
    id: json['id'] as String,
    tur: json['tur'] as String,
    aralikBas: parseZaman(json['aralik_bas']),
    aralikBit: parseZaman(json['aralik_bit']),
    icerik: parseJson(json['icerik']),
    olusturuldu: parseZaman(json['olusturuldu']),
  );

  final String id;
  final String tur;
  final DateTime aralikBas;
  final DateTime aralikBit;
  final Json icerik;
  final DateTime olusturuldu;

  bool get aksamRaporu => tur == 'aksam';
  String? get ozet => icerik['ozet'] as String?;
  List<String> get oneriler =>
      (icerik['oneriler'] as List?)?.cast<String>() ?? const [];

  /// Kural motoru `uyarilar` alanına seviye başına sayı yazar: `{"sari": 4, ...}`.
  /// Sıfır olanlar ve tanınmayan alanlar atlanır; en ağır seviye önce gelir.
  List<(UyariSeviyesi, int)> get uyariSayilari {
    final ham = icerik['uyarilar'];
    if (ham is! Map) return const [];
    return [
      for (final s in UyariSeviyesi.values.reversed)
        if (ham[s.name] case final int n when n > 0) (s, n),
    ];
  }
}
