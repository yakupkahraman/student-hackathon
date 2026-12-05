import '../../utils/json.dart';

/// Acil durum zincirinin adımları (§7.2).
enum AcilAdimi {
  dogrulama('dogrulama'),
  refakatci1('refakatci_1'),
  refakatci2('refakatci_2'),
  hastaSorusu('hasta_sorusu'),
  aramaEkrani('arama_ekrani'),
  kapandi('kapandi');

  const AcilAdimi(this.dbAdi);
  final String dbAdi;

  static AcilAdimi fromDb(String value) =>
      values.firstWhere((a) => a.dbAdi == value);
}

enum AcilTetikleyici { buton, anahtarKelime, kural, ai }

extension AcilTetikleyiciDb on AcilTetikleyici {
  String get dbAdi => switch (this) {
    AcilTetikleyici.anahtarKelime => 'anahtar_kelime',
    _ => name,
  };
}

class AcilOlay {
  const AcilOlay({
    required this.id,
    required this.hastaId,
    required this.tetikleyici,
    required this.adim,
    required this.adimZamani,
    this.kanit = const {},
    this.kapanisNedeni,
  });

  factory AcilOlay.fromJson(Json json) => AcilOlay(
    id: json['id'] as String,
    hastaId: json['hasta_id'] as String,
    tetikleyici: json['tetikleyici'] as String,
    adim: AcilAdimi.fromDb(json['adim'] as String),
    adimZamani: parseZaman(json['adim_zamani']),
    kanit: parseJson(json['kanit']),
    kapanisNedeni: json['kapanis_nedeni'] as String?,
  );

  final String id;
  final String hastaId;
  final String tetikleyici;
  final AcilAdimi adim;
  final DateTime adimZamani;
  final Json kanit;
  final String? kapanisNedeni;

  bool get aktif => adim != AcilAdimi.kapandi;
}
