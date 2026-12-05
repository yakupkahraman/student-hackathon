import '../../utils/json.dart';

/// Refakatçinin hasta hakkında bıraktığı not ("Salı günleri pazara gider").
class HastaNotu {
  const HastaNotu({
    required this.id,
    required this.metin,
    required this.zaman,
    this.yazanId,
  });

  factory HastaNotu.fromJson(Json json) => HastaNotu(
    id: json['id'] as String,
    metin: json['metin'] as String,
    zaman: parseZaman(json['zaman']),
    yazanId: json['yazan_id'] as String?,
  );

  final String id;
  final String metin;
  final DateTime zaman;
  final String? yazanId;
}

enum MesajDurumu { bekliyor, iletildi }

/// Refakatçinin hastaya bıraktığı mesaj.
class RefakatciMesaji {
  const RefakatciMesaji({
    required this.id,
    required this.metin,
    required this.durum,
    this.iletimZamani,
    this.iletildigiZaman,
  });

  factory RefakatciMesaji.fromJson(Json json) => RefakatciMesaji(
    id: json['id'] as String,
    metin: json['metin'] as String? ?? '',
    durum: MesajDurumu.values.byName(json['durum'] as String),
    iletimZamani: parseZamanOrNull(json['iletim_zamani']),
    iletildigiZaman: parseZamanOrNull(json['iletildigi_zaman']),
  );

  final String id;
  final String metin;
  final MesajDurumu durum;
  final DateTime? iletimZamani;
  final DateTime? iletildigiZaman;
}
