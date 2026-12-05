import '../../utils/json.dart';

enum CiktiTuru {
  sohbetDaveti('sohbet_daveti'),
  refakatciMesaji('refakatci_mesaji'),
  hatirlatma('hatirlatma'),
  sakinlestirme('sakinlestirme'),
  yolTarifi('yol_tarifi'),
  iyiMisin('iyi_misin');

  const CiktiTuru(this.dbAdi);
  final String dbAdi;

  static CiktiTuru fromDb(String value) =>
      values.firstWhere((t) => t.dbAdi == value);
}

/// Hastaya söylenecek bir şey (`hasta_ciktilari`); AI ya da kural motoru yazar.
class HastaCiktisi {
  const HastaCiktisi({
    required this.id,
    required this.tur,
    required this.metin,
    required this.olusturuldu,
    this.okunduZamani,
    this.cevap,
  });

  factory HastaCiktisi.fromJson(Json json) => HastaCiktisi(
    id: json['id'] as String,
    tur: CiktiTuru.fromDb(json['tur'] as String),
    metin: json['metin'] as String,
    olusturuldu: parseZaman(json['olusturuldu']),
    okunduZamani: parseZamanOrNull(json['okundu_zamani']),
    cevap: json['cevap'] as String?,
  );

  final String id;
  final CiktiTuru tur;
  final String metin;
  final DateTime olusturuldu;
  final DateTime? okunduZamani;
  final String? cevap;
}
