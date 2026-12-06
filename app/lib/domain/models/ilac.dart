import '../../utils/json.dart';
import 'gun_saati.dart';

/// İlaç saati. İlaç adı ve doz bilerek tutulmaz (§6.2).
class IlacSaati {
  const IlacSaati({required this.id, required this.saat, required this.etiket});

  factory IlacSaati.fromJson(Json json) => IlacSaati(
    id: json['id'] as String,
    saat: GunSaati.parse(json['saat'] as String),
    etiket: json['etiket'] as String,
  );

  final String id;
  final GunSaati saat;
  final String etiket;
}

enum IlacKaynagi {
  hastaBeyan('hasta_beyan'),
  hastaButon('hasta_buton'),
  refakatci('refakatci');

  const IlacKaynagi(this.dbAdi);
  final String dbAdi;

  static IlacKaynagi fromDb(String value) =>
      values.firstWhere((k) => k.dbAdi == value);
}

class IlacKaydi {
  const IlacKaydi({
    required this.id,
    required this.ilacSaatiId,
    required this.tarih,
    required this.alindiZamani,
    required this.kaynak,
  });

  factory IlacKaydi.fromJson(Json json) => IlacKaydi(
    id: json['id'] as String,
    ilacSaatiId: json['ilac_saati_id'] as String,
    tarih: DateTime.parse(json['tarih'] as String),
    alindiZamani: parseZaman(json['alindi_zamani']),
    kaynak: IlacKaynagi.fromDb(json['kaynak'] as String),
  );

  final String id;
  final String ilacSaatiId;
  final DateTime tarih;
  final DateTime alindiZamani;
  final IlacKaynagi kaynak;
}

/// `ilac_alindi` RPC sonucu: K9 çift doz engeli `zatenAlindi` ile döner.
class IlacAlindiSonucu {
  const IlacAlindiSonucu({required this.zatenAlindi, required this.zaman});

  factory IlacAlindiSonucu.fromJson(Json json) => IlacAlindiSonucu(
    zatenAlindi: json['durum'] == 'zaten_alindi',
    zaman: parseZaman(json['zaman']),
  );

  final bool zatenAlindi;
  final DateTime zaman;
}

/// Bir ilaç saatinin belirli bir gündeki durumu.
class IlacGunDurumu {
  const IlacGunDurumu({required this.saat, this.kayit});

  final IlacSaati saat;
  final IlacKaydi? kayit;

  bool get alindi => kayit != null;
}

/// Her ilaç saatini o günün kaydıyla eşler; kayıt yoksa henüz alınmamıştır.
List<IlacGunDurumu> ilacGunDurumu(
  List<IlacSaati> saatler,
  List<IlacKaydi> kayitlar,
  DateTime gun,
) => [
  for (final s in saatler)
    IlacGunDurumu(
      saat: s,
      kayit: kayitlar
          .where((k) => k.ilacSaatiId == s.id && k.tarih == gun)
          .firstOrNull,
    ),
];
