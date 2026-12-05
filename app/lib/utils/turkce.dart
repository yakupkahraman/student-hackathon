/// Özel isimlere belirtme hâli eki: Ahmet → Ahmet'i, Ayşe → Ayşe'yi, Umut → Umut'u.
/// Arayüz metinlerinde ("Ahmet'i ara") isim değiştikçe ek de doğru olsun diye.
String belirtmeHali(String ad) {
  if (ad.isEmpty) return ad;
  const unluler = 'aeıioöuüAEIİOÖUÜ';
  final kucuk = ad.toLowerCase();
  String? sonUnlu;
  for (var i = kucuk.length - 1; i >= 0; i--) {
    if (unluler.contains(kucuk[i])) {
      sonUnlu = kucuk[i];
      break;
    }
  }
  final ek = switch (sonUnlu) {
    'a' || 'ı' => 'ı',
    'e' || 'i' => 'i',
    'o' || 'u' => 'u',
    'ö' || 'ü' => 'ü',
    _ => 'i',
  };
  final unluyleBitiyor = unluler.contains(kucuk[kucuk.length - 1]);
  return "$ad'${unluyleBitiyor ? 'y' : ''}$ek";
}
