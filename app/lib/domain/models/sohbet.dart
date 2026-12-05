import '../../utils/json.dart';
import 'profil.dart';

/// AI servisinin `/chat` cevabındaki eylemler (§5.1).
sealed class SohbetEylemi {
  const SohbetEylemi();

  static SohbetEylemi? fromJson(Json json) => switch (json['tip']) {
    'ara' => AraEylemi(
      kisiAdi: json['kisi_adi'] as String? ?? '',
      telefon: json['telefon'] as String?,
    ),
    'acil_basladi' => const AcilBasladiEylemi(),
    _ => null,
  };
}

class AraEylemi extends SohbetEylemi {
  const AraEylemi({required this.kisiAdi, this.telefon});

  final String kisiAdi;
  final String? telefon;
}

class AcilBasladiEylemi extends SohbetEylemi {
  const AcilBasladiEylemi();
}

class SohbetCevabi {
  const SohbetCevabi({
    required this.konusmaId,
    required this.konusmaMetni,
    required this.ekranMetni,
    this.kaynaklar = const [],
    this.eylemler = const [],
  });

  factory SohbetCevabi.fromJson(Json json) => SohbetCevabi(
    konusmaId: json['konusma_id'] as String,
    konusmaMetni: json['konusma_metni'] as String,
    ekranMetni:
        json['ekran_metni'] as String? ?? json['konusma_metni'] as String,
    kaynaklar: (json['kaynaklar'] as List?)?.cast<String>() ?? const [],
    eylemler: [
      for (final e in (json['eylemler'] as List?) ?? const [])
        ?SohbetEylemi.fromJson(Map<String, dynamic>.from(e as Map)),
    ],
  );

  final String konusmaId;
  final String konusmaMetni;
  final String ekranMetni;
  final List<String> kaynaklar;
  final List<SohbetEylemi> eylemler;
}

/// Sohbet ekranında gösterilen tek mesaj.
class SohbetMesaji {
  const SohbetMesaji({
    required this.gonderen,
    required this.metin,
    required this.zaman,
  });

  final KullaniciRolu? gonderen;
  final String metin;
  final DateTime zaman;

  /// `null` gönderen: Myosa.
  bool get myosaMi => gonderen == null;
}
