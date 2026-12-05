import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:myosa/data/repositories/acil_repository.dart';
import 'package:myosa/data/repositories/sohbet_repository.dart';
import 'package:myosa/data/services/tts_service.dart';
import 'package:myosa/di/providers.dart';
import 'package:myosa/di/session.dart';
import 'package:myosa/domain/clock.dart';
import 'package:myosa/domain/models/acil_olay.dart';
import 'package:myosa/domain/models/hasta_ciktisi.dart';
import 'package:myosa/domain/models/profil.dart';
import 'package:myosa/domain/models/sohbet.dart';
import 'package:myosa/ui/features/patient/view_models/patient_home_view_model.dart';

class FakeTts implements TtsService {
  final soylenenler = <String>[];

  @override
  Future<void> konus(String metin) async => soylenenler.add(metin);

  @override
  Future<void> sus() async {}
}

class FakeSohbet implements SohbetRepository {
  FakeSohbet({this.hata = false});

  final bool hata;
  final sorular = <String>[];

  @override
  bool get kullanilabilir => true;

  @override
  Future<void> servisiUyandir() async {}

  @override
  Future<SohbetCevabi> gonder({
    required KullaniciRolu rol,
    required String metin,
    required DateTime zaman,
  }) async {
    sorular.add(metin);
    if (hata) throw Exception('AI kapalı');
    return const SohbetCevabi(
      konusmaId: 'c1',
      konusmaMetni: 'Bugün pazara gidecektin.',
      ekranMetni: 'Bugün pazara gidecektin.',
    );
  }

  @override
  void sifirla() {}
}

class FakeAcil implements AcilRepository {
  final baslatilanlar = <AcilTetikleyici>[];

  @override
  Future<void> baslat(AcilTetikleyici t, {Map<String, dynamic>? kanit}) async =>
      baslatilanlar.add(t);

  @override
  Future<void> ciktiOkundu(String id, {String? cevap}) async {}

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

const _ahmet = Refakatci(
  sira: 1,
  profil: Profil(
    userId: 'r1',
    rol: KullaniciRolu.refakatci,
    ad: 'Ahmet Yılmaz',
    telefon: '+905550000000',
  ),
);

void main() {
  late FakeTts tts;
  late FakeAcil acil;
  late StreamController<List<HastaCiktisi>> ciktilar;

  ProviderContainer olustur(FakeSohbet sohbet) {
    final container = ProviderContainer.test(
      overrides: [
        ttsServiceProvider.overrideWithValue(tts),
        acilRepositoryProvider.overrideWithValue(acil),
        sohbetRepositoryProvider.overrideWithValue(sohbet),
        clockProvider.overrideWithValue(const Clock()),
        hastaCiktilariProvider.overrideWith((ref) => ciktilar.stream),
        refakatcilerProvider.overrideWith((ref) async => const [_ahmet]),
        aktifAcilProvider.overrideWith((ref) => Stream.value(null)),
        ilacSaatleriProvider.overrideWith((ref) async => const []),
        ilacKayitlariProvider.overrideWith((ref) async => const []),
      ],
    );
    // Ekran durumu da dinlensin: VM ile birlikte yaşadığında döngü hatası testte yakalanır.
    container.listen(patientHomeStateProvider, (_, _) {});
    // Notifier'ı başlat ki çıktı dinleyicisi kurulsun.
    container.listen(patientHomeViewModelProvider, (_, _) {});
    return container;
  }

  setUp(() {
    tts = FakeTts();
    acil = FakeAcil();
    ciktilar = StreamController();
  });

  tearDown(() => ciktilar.close());

  test('AI cevabı gösterilir ve seslendirilir', () async {
    final sohbet = FakeSohbet();
    final c = olustur(sohbet);
    await c
        .read(patientHomeViewModelProvider.notifier)
        .metinGonder('Bugün ne yapıyordum?');

    final icerik = c.read(patientHomeViewModelProvider).icerik;
    expect(icerik, isA<Cevap>());
    expect((icerik as Cevap).metin, 'Bugün pazara gidecektin.');
    expect(tts.soylenenler, contains('Bugün pazara gidecektin.'));
    expect(acil.baslatilanlar, isEmpty);
  });

  test('acil ifade AI beklenmeden acil zincirini başlatır (K2)', () async {
    final c = olustur(FakeSohbet());
    await c
        .read(patientHomeViewModelProvider.notifier)
        .metinGonder('Düştüm kalkamıyorum');
    expect(acil.baslatilanlar, [AcilTetikleyici.anahtarKelime]);
  });

  test('AI yoksa refakatçiyi aramayı önerir', () async {
    final c = olustur(FakeSohbet(hata: true));
    await c.read(refakatcilerProvider.future);
    await c.read(patientHomeViewModelProvider.notifier).metinGonder('Merhaba');

    expect(c.read(patientHomeViewModelProvider).icerik, isA<HastaHata>());
    expect(
      tts.soylenenler.last,
      "Şu an cevap veremiyorum. Ahmet'i arayalım mı?",
    );
  });

  test('ilk yüklemedeki çıktılar okunmaz, yeni gelen okunur', () async {
    final c = olustur(FakeSohbet());
    final eski = HastaCiktisi(
      id: 'eski',
      tur: CiktiTuru.hatirlatma,
      metin: 'Eski hatırlatma',
      olusturuldu: DateTime(2026, 12, 5, 8),
    );
    final yeni = HastaCiktisi(
      id: 'yeni',
      tur: CiktiTuru.refakatciMesaji,
      metin: 'Ahmet sana bir mesaj bıraktı: Akşam geliyorum.',
      olusturuldu: DateTime(2026, 12, 5, 10),
    );

    ciktilar.add([eski]);
    await pumpEventQueue();
    expect(c.read(patientHomeViewModelProvider).icerik, isA<Karsilama>());

    ciktilar.add([yeni, eski]);
    await pumpEventQueue();
    final icerik = c.read(patientHomeViewModelProvider).icerik;
    expect(icerik, isA<Duyuru>());
    expect((icerik as Duyuru).cikti.id, 'yeni');
    expect(tts.soylenenler, [yeni.metin]);
  });

  test('"İyi misin?" çıktısı duyuru olarak gösterilmez', () async {
    final c = olustur(FakeSohbet());
    ciktilar.add(const []);
    await pumpEventQueue();
    ciktilar.add([
      HastaCiktisi(
        id: 'iyi',
        tur: CiktiTuru.iyiMisin,
        metin: 'İyi misin?',
        olusturuldu: DateTime(2026, 12, 5, 10),
      ),
    ]);
    await pumpEventQueue();
    expect(c.read(patientHomeViewModelProvider).icerik, isA<Karsilama>());
    expect(tts.soylenenler, isEmpty);
  });

  test(
    'bekleyen ilaç yokken "İçtim" komutu hata vermeden false döner',
    () async {
      final c = olustur(FakeSohbet());
      await c.read(ilacSaatleriProvider.future);
      expect(
        await c.read(patientHomeViewModelProvider.notifier).ilacIctim(),
        isFalse,
      );
    },
  );
}
