import '../../utils/json.dart';

enum KullaniciRolu { hasta, refakatci }

/// `profiller` tablosunun satırı (§6.2).
class Profil {
  const Profil({
    required this.userId,
    required this.rol,
    required this.ad,
    this.telefon,
    this.dil = 'tr',
    this.ulke = 'TR',
  });

  factory Profil.fromJson(Json json) => Profil(
    userId: json['user_id'] as String,
    rol: KullaniciRolu.values.byName(json['rol'] as String),
    ad: json['ad'] as String,
    telefon: json['telefon'] as String?,
    dil: json['dil'] as String? ?? 'tr',
    ulke: json['ulke'] as String? ?? 'TR',
  );

  final String userId;
  final KullaniciRolu rol;
  final String ad;
  final String? telefon;
  final String dil;
  final String ulke;

  String get kisaAd => ad.split(' ').first;
}

/// Hastaya bağlı refakatçi (bağlantı sırası + profil).
class Refakatci {
  const Refakatci({required this.sira, required this.profil});

  final int sira;
  final Profil profil;

  String get kisaAd => profil.kisaAd;
  String? get telefon => profil.telefon;
}
