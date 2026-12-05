import '../../utils/json.dart';
import 'gun_saati.dart';

class Konum {
  const Konum({
    required this.id,
    required this.zaman,
    required this.enlem,
    required this.boylam,
    this.bilinenYer,
    this.bolgeIci,
  });

  factory Konum.fromJson(Json json) => Konum(
    id: json['id'] as String,
    zaman: parseZaman(json['zaman']),
    enlem: (json['enlem'] as num).toDouble(),
    boylam: (json['boylam'] as num).toDouble(),
    bilinenYer: json['bilinen_yer'] as String?,
    bolgeIci: json['bolge_ici'] as bool?,
  );

  final String id;
  final DateTime zaman;
  final double enlem;
  final double boylam;
  final String? bilinenYer;

  /// Veritabanı tetikleyicisi hesaplar.
  final bool? bolgeIci;
}

class GuvenliBolge {
  const GuvenliBolge({
    required this.id,
    required this.ad,
    required this.enlem,
    required this.boylam,
    required this.yaricapM,
    this.izinliBas,
    this.izinliBit,
  });

  factory GuvenliBolge.fromJson(Json json) => GuvenliBolge(
    id: json['id'] as String,
    ad: json['ad'] as String,
    enlem: (json['enlem'] as num).toDouble(),
    boylam: (json['boylam'] as num).toDouble(),
    yaricapM: json['yaricap_m'] as int,
    izinliBas: switch (json['izinli_bas']) {
      final String s => GunSaati.parse(s),
      _ => null,
    },
    izinliBit: switch (json['izinli_bit']) {
      final String s => GunSaati.parse(s),
      _ => null,
    },
  );

  final String id;
  final String ad;
  final double enlem;
  final double boylam;
  final int yaricapM;
  final GunSaati? izinliBas;
  final GunSaati? izinliBit;
}

class CihazDurumu {
  const CihazDurumu({
    this.sonSinyal,
    this.pil,
    this.konumIzni,
    this.bildirimIzni,
  });

  factory CihazDurumu.fromJson(Json json) => CihazDurumu(
    sonSinyal: parseZamanOrNull(json['son_sinyal']),
    pil: json['pil'] as int?,
    konumIzni: json['konum_izni'] as bool?,
    bildirimIzni: json['bildirim_izni'] as bool?,
  );

  final DateTime? sonSinyal;
  final int? pil;
  final bool? konumIzni;
  final bool? bildirimIzni;
}
