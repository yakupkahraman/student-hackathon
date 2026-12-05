import 'package:material_ui/material_ui.dart';

/// Defter paleti (docs/ARCHITECTURE.md §10). Widget'lar renge yalnızca buradan erişir.
abstract final class MyosaColors {
  static const kagit = Color(0xFFF6EFE3);
  static const yuzey = Color(0xFFFFFDF8);
  static const murekkep = Color(0xFF2B2420);
  static const ikincil = Color(0xFF68615B);
  static const kenarlik = Color(0xFFD6CFC4);
  static const birincil = Color(0xFF2E5C99);
  static const birincilUzeri = Color(0xFFFFFFFF);

  /// Kâğıt üzerinde kontrastı düşük: yalnızca logo ve dekor, asla metin.
  static const markaMavi = Color(0xFF6B9BD8);

  /// Küçük işaretler; metin rengi değildir.
  static const vurgu = Color(0xFFE8B83A);

  static const basariNokta = Color(0xFF6F8F72);
  static const basariMetin = Color(0xFF465A48);

  static const uyariSariZemin = Color(0xFFF6E3B0);
  static const uyariSariMetin = murekkep;
  static const uyariTuruncu = Color(0xFFB4532A);
  static const uyariKirmizi = Color(0xFFA8322D);
  static const uyariUzeri = Color(0xFFFFFFFF);

  /// Harita üzerindeki güvenli bölge dolgusu (yarı saydam marka mavisi).
  static const bolgeDolgu = Color(0x336B9BD8);
}

abstract final class MyosaSpacing {
  static const xs = 4.0;
  static const sm = 8.0;
  static const md = 16.0;
  static const lg = 24.0;
  static const xl = 32.0;
  static const xxl = 48.0;
}

abstract final class MyosaRadius {
  static const sm = 8.0;
  static const md = 16.0;
  static const lg = 24.0;
  static const tam = 999.0;
}

/// Hasta ekranında metin en az 18 pt, altyazı en az 24 pt (§10).
abstract final class MyosaTextSize {
  static const kucuk = 13.0;
  static const govde = 16.0;
  static const hastaGovde = 20.0;
  static const hastaAltyazi = 26.0;
  static const hastaButon = 22.0;
  static const baslik = 20.0;
  static const hastaSaat = 56.0;
  static const acilAdres = 30.0;
}

abstract final class MyosaSizes {
  static const dokunmaMin = 48.0;
  static const hastaButonYukseklik = 72.0;
  static const konusButonCap = 168.0;
  static const acilButonCap = 96.0;
  static const ikonKucuk = 18.0;
  static const ikon = 24.0;
  static const ikonBuyuk = 48.0;
  static const ikonDev = 72.0;
  static const formGenislikMax = 420.0;
  static const haritaKucuk = 180.0;
  static const haritaIsaret = 40.0;
  static const cizgiInce = 1.0;
  static const cizgiKalin = 4.0;
}
