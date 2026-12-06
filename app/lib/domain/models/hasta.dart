import '../../utils/json.dart';
import 'gun_saati.dart';

/// `hastalar.evre` değerleri. Arayüzde teşhis dili yerine "günlük yardım ihtiyacı" olarak sorulur.
enum Evre { hafif, orta, ileri }

/// `hastalar` tablosunun satırı.
class Hasta {
  const Hasta({
    required this.id,
    required this.userId,
    required this.gercekAd,
    required this.evre,
    required this.saatDilimi,
    required this.gunBatimiBas,
    required this.gunBatimiBit,
    required this.uzaklikEsigiM,
    required this.donmemeEsigiDk,
    required this.demoSaatFarki,
    this.adresMetni,
    this.evEnlem,
    this.evBoylam,
    this.profil = const {},
  });

  factory Hasta.fromJson(Json json) => Hasta(
    id: json['id'] as String,
    userId: json['user_id'] as String,
    gercekAd: json['gercek_ad'] as String,
    evre: json['evre'] as String,
    adresMetni: json['adres_metni'] as String?,
    evEnlem: (json['ev_enlem'] as num?)?.toDouble(),
    evBoylam: (json['ev_boylam'] as num?)?.toDouble(),
    saatDilimi: json['saat_dilimi'] as String,
    gunBatimiBas: GunSaati.parse(json['gun_batimi_bas'] as String),
    gunBatimiBit: GunSaati.parse(json['gun_batimi_bit'] as String),
    uzaklikEsigiM: json['uzaklik_esigi_m'] as int,
    donmemeEsigiDk: json['donmeme_esigi_dk'] as int,
    demoSaatFarki: parseInterval(json['demo_saat_farki']),
    profil: parseJson(json['profil']),
  );

  final String id;
  final String userId;
  final String gercekAd;
  final String evre;
  final String? adresMetni;
  final double? evEnlem;
  final double? evBoylam;
  final String saatDilimi;
  final GunSaati gunBatimiBas;
  final GunSaati gunBatimiBit;
  final int uzaklikEsigiM;
  final int donmemeEsigiDk;
  final Duration demoSaatFarki;
  final Json profil;

  String get kisaAd => gercekAd.split(' ').first;

  bool get evKonumuVar => evEnlem != null && evBoylam != null;
}
