import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:myosa/domain/models/kayit.dart';
import 'package:myosa/domain/models/bildirim.dart';
import 'package:myosa/domain/models/gun_saati.dart';
import 'package:myosa/domain/models/ilac.dart';
import 'package:myosa/domain/models/profil.dart';
import 'package:myosa/domain/models/sohbet.dart';
import 'package:myosa/domain/models/takvim_ogesi.dart';
import 'package:myosa/routing/router.dart';
import 'package:myosa/routing/routes.dart';
import 'package:myosa/ui/features/patient/view_models/patient_home_view_model.dart';

IlacKaydi _kayit(String saatId, DateTime gun) => IlacKaydi(
  id: 'k-$saatId',
  ilacSaatiId: saatId,
  tarih: gun,
  alindiZamani: gun.add(const Duration(hours: 9)),
  kaynak: IlacKaynagi.hastaButon,
);

void main() {
  final sabah = IlacSaati(
    id: 's1',
    saat: const GunSaati(9, 0),
    etiket: 'sabah ilacı',
  );
  final aksam = IlacSaati(
    id: 's2',
    saat: const GunSaati(21, 0),
    etiket: 'akşam ilacı',
  );
  final bugun = DateTime(2026, 12, 5);

  group('bekleyenIlac ("İçtim" düğmesi)', () {
    test('saatin ±90 dk içinde ve teyitsizse gösterilir', () {
      final simdi = DateTime(2026, 12, 5, 9, 40);
      expect(bekleyenIlac([sabah, aksam], const [], simdi), sabah);
    });

    test('bugün teyit edildiyse gösterilmez', () {
      final simdi = DateTime(2026, 12, 5, 9, 40);
      expect(bekleyenIlac([sabah], [_kayit('s1', bugun)], simdi), isNull);
    });

    test('dünkü kayıt bugünü kapatmaz', () {
      final simdi = DateTime(2026, 12, 5, 9, 40);
      final dun = bugun.subtract(const Duration(days: 1));
      expect(bekleyenIlac([sabah], [_kayit('s1', dun)], simdi), sabah);
    });

    test('pencere dışında gösterilmez', () {
      expect(
        bekleyenIlac([sabah], const [], DateTime(2026, 12, 5, 14)),
        isNull,
      );
    });
  });

  test('siradakiPlan yalnızca bugünün bitmemiş ilk planı', () {
    final simdi = DateTime(2026, 12, 5, 12);
    final plan = [
      TakvimOgesi(
        id: '1',
        baslik: 'Kahvaltı',
        baslangic: DateTime(2026, 12, 5, 9),
      ),
      TakvimOgesi(
        id: '2',
        baslik: 'Pazar',
        baslangic: DateTime(2026, 12, 5, 15),
      ),
      TakvimOgesi(
        id: '3',
        baslik: 'Yarın',
        baslangic: DateTime(2026, 12, 6, 10),
      ),
    ];
    expect(siradakiPlan(plan, simdi)?.baslik, 'Pazar');
    expect(siradakiPlan(plan.sublist(2), simdi), isNull);
  });

  test('ilacGunDurumu her saati o günün kaydıyla eşler', () {
    final durum = ilacGunDurumu([sabah, aksam], [_kayit('s1', bugun)], bugun);
    expect(durum.map((d) => d.alindi), [true, false]);
  });

  group('yonlendir', () {
    const hasta = Profil(userId: 'u', rol: KullaniciRolu.hasta, ad: 'Ayşe');
    const refakatci = Profil(
      userId: 'r',
      rol: KullaniciRolu.refakatci,
      ad: 'Ahmet',
    );

    test('profil yüklenirken splash', () {
      expect(yonlendir(const AsyncLoading(), Routes.giris), Routes.splash);
    });

    test('oturum yoksa karşılama; giriş ve kayıt açık kalır', () {
      expect(yonlendir(const AsyncData(null), Routes.splash), Routes.karsilama);
      expect(yonlendir(const AsyncData(null), Routes.demo), Routes.karsilama);
      expect(yonlendir(const AsyncData(null), Routes.karsilama), isNull);
      expect(yonlendir(const AsyncData(null), Routes.giris), isNull);
      expect(yonlendir(const AsyncData(null), Routes.kayit), isNull);
    });

    test('profil yüklenemezse karşılama', () {
      final hata = AsyncError<Profil?>(Exception('ağ'), StackTrace.empty);
      expect(yonlendir(hata, Routes.splash), Routes.karsilama);
      expect(yonlendir(hata, Routes.giris), isNull);
    });

    test('rol kendi ana ekranına gider ve diğer role giremez', () {
      expect(yonlendir(const AsyncData(hasta), Routes.giris), Routes.hasta);
      expect(yonlendir(const AsyncData(hasta), Routes.demo), Routes.hasta);
      expect(
        yonlendir(const AsyncData(refakatci), Routes.hasta),
        Routes.refakatci,
      );
      expect(yonlendir(const AsyncData(refakatci), Routes.demo), isNull);
    });
  });

  group('JSON ayrıştırma', () {
    test('Bildirim', () {
      final b = Bildirim.fromJson({
        'id': 'b1',
        'hasta_id': 'h1',
        'seviye': 'turuncu',
        'kaynak': 'kural',
        'sinyal': 'uzaklik',
        'baslik': 'Ayşe evden uzaklaştı',
        'metin': '1,4 km',
        'kanit': {'konum_id': 'k1'},
        'olusturuldu': '2026-12-05T10:00:00+00:00',
        'durum': 'yeni',
        'geri_bildirim': 'dogru_uyari',
      });
      expect(b.seviye, UyariSeviyesi.turuncu);
      expect(b.acik, isTrue);
      expect(b.konumId, 'k1');
      expect(b.geriBildirim, GeriBildirim.dogruUyari);
      expect(UyariSeviyesi.kirmizi.enAz(UyariSeviyesi.turuncu), isTrue);
      expect(UyariSeviyesi.sari.enAz(UyariSeviyesi.turuncu), isFalse);
    });

    test('SohbetCevabi bilinmeyen eylemleri atlar', () {
      final c = SohbetCevabi.fromJson({
        'konusma_id': 'c1',
        'konusma_metni': 'Ahmet’i arıyorum.',
        'eylemler': [
          {'tip': 'ara', 'kisi_adi': 'Ahmet', 'telefon': '+90555'},
          {'tip': 'bilinmeyen'},
          {'tip': 'acil_basladi'},
        ],
      });
      expect(c.ekranMetni, c.konusmaMetni);
      expect(c.eylemler, hasLength(2));
      expect(c.eylemler.first, isA<AraEylemi>());
      expect(c.eylemler.last, isA<AcilBasladiEylemi>());
    });

    test('IlacAlindiSonucu çift dozu ayırt eder', () {
      final s = IlacAlindiSonucu.fromJson({
        'durum': 'zaten_alindi',
        'zaman': '2026-12-05T06:10:00Z',
      });
      expect(s.zatenAlindi, isTrue);
    });
  });

  test('rapor uyarı sayıları seviye haritasından okunur, ağır olan önce', () {
    Rapor rapor(Object? uyarilar) => Rapor(
      id: 'r',
      tur: 'aksam',
      aralikBas: DateTime(2026, 12, 5),
      aralikBit: DateTime(2026, 12, 6),
      icerik: {'uyarilar': uyarilar},
      olusturuldu: DateTime(2026, 12, 5, 21),
    );
    expect(rapor({'sari': 4, 'turuncu': 0, 'kirmizi': 1}).uyariSayilari, [
      (UyariSeviyesi.kirmizi, 1),
      (UyariSeviyesi.sari, 4),
    ]);
    expect(rapor(['eski biçim']).uyariSayilari, isEmpty);
    expect(rapor(null).uyariSayilari, isEmpty);
  });
}
