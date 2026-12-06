/// Ülkeye göre acil numara (§7.2). Uygulama numarayı kendisi arayamaz; tuşlanmış olarak açar.
String acilNumara(String ulke) => switch (ulke.toUpperCase()) {
  'US' => '911',
  'GB' => '999',
  'AU' => '000',
  _ => '112',
};

/// K2 anahtar kelimeleri; dile göre (§9.6).
const acilIfadeler = <String, List<String>>{
  'tr': [
    'düştüm',
    'kayboldum',
    'yardım et',
    'imdat',
    'nerdeyim bilmiyorum',
    'neredeyim bilmiyorum',
  ],
};

abstract final class Sureler {
  /// Cevap bu sürede gelmezse uygulama kendi ara cümlesini söyler (§5.1).
  static const araCumle = Duration(milliseconds: 1500);
  static const aiZamanAsimi = Duration(seconds: 90);

  /// Ücretsiz sunucu uykudan yaklaşık bir dakikada uyanır; uyandırma isteği bunu bekler.
  static const aiUyandirma = Duration(seconds: 90);
  static const heartbeat = Duration(minutes: 5);
  static const konumOrnekleme = Duration(minutes: 2);
  static const acilBasiliTut = Duration(seconds: 2);

  /// Erken bırakılınca dolgu hızla boşalır; yavaş geri çekilse takılmış gibi görünür.
  static const acilBirak = Duration(milliseconds: 200);

  /// Cevap beklenirken nokta animasyonunun bir turu.
  static const yaziyor = Duration(milliseconds: 1200);
  static const saatTiki = Duration(seconds: 15);

  /// Karşılamada logonun açılışı; yavaş olmalı ki çiçek açıyormuş gibi okunsun.
  static const logoAcilis = Duration(milliseconds: 3000);

  /// Refakatçi kodu gösterirken hastanın bağlanıp bağlanmadığına bu aralıkla bakılır.
  static const baglantiKontrol = Duration(seconds: 4);
}

/// Harita karoları. Genel OSM sunucusu demo uygulamalara karo başına saniyeler süren yanıt
/// veriyor ve kullanım politikası buna izin vermiyor; Esri anahtarsız ve hızlı.
/// Sıra {z}/{y}/{x}: ArcGIS satırı sütundan önce ister.
abstract final class HaritaKarolari {
  static const url =
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}';
  static const enYuksekZoom = 19;
}

/// Demo panelindeki hazır konumlar (seed'deki güvenli bölgelerle uyumlu).
abstract final class DemoKonumlari {
  static const ev = (enlem: 41.0478, boylam: 29.0083);
  static const carsi = (enlem: 41.0429, boylam: 29.0055);
  static const yakin = (enlem: 41.0600, boylam: 29.0110);
  static const uzak = (enlem: 41.0800, boylam: 29.0300);
}

/// Supabase Auth'un varsayılan alt sınırı; aşağısını sunucu zaten reddeder.
const sifreMinUzunluk = 6;

/// hasta_daveti_olustur'un ürettiği kodun uzunluğu.
const baglantiKoduUzunluk = 6;

/// Hasta sohbetinde ekranda tutulan en fazla baloncuk (son 4 soru-cevap).
const sohbetBalonSiniri = 8;
