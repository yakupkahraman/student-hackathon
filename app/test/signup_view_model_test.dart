import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:myosa/data/repositories/auth_repository.dart';
import 'package:myosa/di/providers.dart';
import 'package:myosa/ui/features/auth/view_models/signup_view_model.dart';

class FakeAuth implements AuthRepository {
  FakeAuth({this.oturumAcilir = false, this.hata = false});

  final bool oturumAcilir;
  final bool hata;
  final kayitlar = <(String, String)>[];

  @override
  Future<bool> kayitOl({
    required String ad,
    required String telefon,
    required String eposta,
    required String sifre,
  }) async {
    if (hata) throw Exception('ağ');
    kayitlar.add((ad, eposta));
    return oturumAcilir;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  (ProviderContainer, FakeAuth) kur(FakeAuth auth) {
    final container = ProviderContainer(
      overrides: [authRepositoryProvider.overrideWithValue(auth)],
    );
    addTearDown(container.dispose);
    // autoDispose provider testin ortasında atılmasın.
    container.listen(signupViewModelProvider, (_, _) {});
    return (container, auth);
  }

  Future<KayitState> kayit(
    ProviderContainer c, {
    String ad = 'Ahmet Yılmaz',
    String telefon = '+90 555 000 00 00',
    String eposta = 'ahmet@ornek.com',
    String sifre = 'gizli123',
  }) async {
    await c
        .read(signupViewModelProvider.notifier)
        .kayitOl(ad: ad, telefon: telefon, eposta: eposta, sifre: sifre);
    return c.read(signupViewModelProvider);
  }

  test('boş alan varsa sunucuya gitmez', () async {
    final (c, auth) = kur(FakeAuth());
    expect((await kayit(c, ad: '  ')).durum, KayitDurumu.eksikBilgi);
    expect(auth.kayitlar, isEmpty);
  });

  test('kısa şifre sunucuya gitmez', () async {
    final (c, auth) = kur(FakeAuth());
    expect((await kayit(c, sifre: '123')).durum, KayitDurumu.kisaSifre);
    expect(auth.kayitlar, isEmpty);
  });

  test(
    'e-posta onayı gerekiyorsa adresi gösterir; boşlukları temizler',
    () async {
      final (c, auth) = kur(FakeAuth());
      final durum = await kayit(c, ad: ' Ahmet ', eposta: ' ahmet@ornek.com ');
      expect(durum.durum, KayitDurumu.onayBekliyor);
      expect(durum.eposta, 'ahmet@ornek.com');
      expect(auth.kayitlar, [('Ahmet', 'ahmet@ornek.com')]);
    },
  );

  test('oturum hemen açılırsa form boşa döner', () async {
    final (c, _) = kur(FakeAuth(oturumAcilir: true));
    expect((await kayit(c)).durum, KayitDurumu.bos);
  });

  test('sunucu hatası', () async {
    final (c, _) = kur(FakeAuth(hata: true));
    expect((await kayit(c)).durum, KayitDurumu.hata);
  });
}
