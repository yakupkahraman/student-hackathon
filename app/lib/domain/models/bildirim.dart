import '../../utils/json.dart';

enum UyariSeviyesi {
  sari,
  turuncu,
  kirmizi;

  bool enAz(UyariSeviyesi diger) => index >= diger.index;
}

enum UyariKaynagi { kural, ai }

enum UyariDurumu { yeni, iletildi, goruldu, ustlenildi, cozuldu }

enum GeriBildirim {
  dogruUyari('dogru_uyari'),
  normal('normal');

  const GeriBildirim(this.dbAdi);
  final String dbAdi;

  static GeriBildirim? fromDb(String? value) =>
      values.where((g) => g.dbAdi == value).firstOrNull;
}

/// Refakatçiye giden uyarı (`bildirimler`).
class Bildirim {
  const Bildirim({
    required this.id,
    required this.hastaId,
    required this.seviye,
    required this.kaynak,
    required this.baslik,
    required this.metin,
    required this.olusturuldu,
    required this.durum,
    this.sinyal,
    this.kanit = const {},
    this.ustlenenId,
    this.geriBildirim,
    this.acilOlayId,
  });

  factory Bildirim.fromJson(Json json) => Bildirim(
    id: json['id'] as String,
    hastaId: json['hasta_id'] as String,
    seviye: UyariSeviyesi.values.byName(json['seviye'] as String),
    kaynak: UyariKaynagi.values.byName(json['kaynak'] as String),
    sinyal: json['sinyal'] as String?,
    baslik: json['baslik'] as String,
    metin: json['metin'] as String,
    kanit: parseJson(json['kanit']),
    olusturuldu: parseZaman(json['olusturuldu']),
    durum: UyariDurumu.values.byName(json['durum'] as String),
    ustlenenId: json['ustlenen_id'] as String?,
    geriBildirim: GeriBildirim.fromDb(json['geri_bildirim'] as String?),
    acilOlayId: json['acil_olay_id'] as String?,
  );

  final String id;
  final String hastaId;
  final UyariSeviyesi seviye;
  final UyariKaynagi kaynak;
  final String? sinyal;
  final String baslik;
  final String metin;
  final Json kanit;
  final DateTime olusturuldu;
  final UyariDurumu durum;
  final String? ustlenenId;
  final GeriBildirim? geriBildirim;
  final String? acilOlayId;

  bool get acik =>
      durum == UyariDurumu.yeni ||
      durum == UyariDurumu.iletildi ||
      durum == UyariDurumu.goruldu;

  String? get konumId => kanit['konum_id'] as String?;
}
