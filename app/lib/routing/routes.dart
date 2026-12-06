abstract final class Routes {
  static const splash = '/';
  static const karsilama = '/karsilama';
  static const giris = '/giris';
  static const kayit = '/kayit';
  static const rol = '/rol';
  static const kod = '/kod';
  static const hasta = '/hasta';
  static const refakatci = '/refakatci';
  static const zaman = '/refakatci/zaman';
  static const takvim = '/refakatci/takvim';
  static const ilac = '/refakatci/ilac';
  static const notlar = '/refakatci/notlar';
  static const mesajlar = '/refakatci/mesajlar';
  static const raporlar = '/refakatci/raporlar';
  static const demo = '/refakatci/demo';

  static String uyari(String id) => '/refakatci/uyari/$id';
}
