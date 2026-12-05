import '../../utils/json.dart';
import 'profil.dart';

class TakvimOgesi {
  const TakvimOgesi({
    required this.id,
    required this.baslik,
    required this.baslangic,
    this.bitis,
    this.yerAdi,
    this.ekleyenRol,
  });

  factory TakvimOgesi.fromJson(Json json) => TakvimOgesi(
    id: json['id'] as String,
    baslik: json['baslik'] as String,
    baslangic: parseZaman(json['baslangic']),
    bitis: parseZamanOrNull(json['bitis']),
    yerAdi: json['yer_adi'] as String?,
    ekleyenRol: switch (json['ekleyen_rol']) {
      final String rol => KullaniciRolu.values.byName(rol),
      _ => null,
    },
  );

  final String id;
  final String baslik;
  final DateTime baslangic;
  final DateTime? bitis;
  final String? yerAdi;
  final KullaniciRolu? ekleyenRol;
}
