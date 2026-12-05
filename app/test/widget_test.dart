import 'package:flutter_test/flutter_test.dart';
import 'package:myosa/domain/clock.dart';
import 'package:myosa/domain/models/gun_saati.dart';
import 'package:myosa/domain/use_cases/keyword_guard.dart';
import 'package:myosa/config/constants.dart';
import 'package:myosa/utils/json.dart';
import 'package:myosa/utils/turkce.dart';

void main() {
  group('Clock', () {
    test('demo kayması şimdiye eklenir', () {
      final gercek = DateTime.now();
      final kaymis = const Clock(Duration(hours: 3)).now();
      expect(kaymis.difference(gercek).inMinutes, closeTo(180, 1));
    });
  });

  group('parseInterval', () {
    test('Postgres interval biçimleri', () {
      expect(parseInterval('00:00:00'), Duration.zero);
      expect(parseInterval('01:30:00'), const Duration(hours: 1, minutes: 30));
      expect(
        parseInterval('1 day 02:00:00'),
        const Duration(days: 1, hours: 2),
      );
      expect(parseInterval('-00:30:00'), const Duration(minutes: -30));
      expect(parseInterval(null), Duration.zero);
    });
  });

  test('GunSaati ayrıştırma ve sıralama', () {
    final sabah = GunSaati.parse('09:00:00');
    final aksam = GunSaati.parse('21:05:00');
    expect(sabah.metin, '09:00');
    expect(aksam.sqlMetni, '21:05:00');
    expect(sabah.compareTo(aksam), lessThan(0));
  });

  group('KeywordGuard (K2)', () {
    final guard = KeywordGuard(acilIfadeler['tr']!);

    test('acil ifadeleri büyük/küçük harften bağımsız yakalar', () {
      expect(guard.acilMi('Düştüm, kalkamıyorum'), isTrue);
      expect(guard.acilMi('İMDAT'), isTrue);
      expect(guard.acilMi('nerdeyim  bilmiyorum'), isTrue);
    });

    test('sıradan cümleler acil sayılmaz', () {
      expect(guard.acilMi('Bugün ne yapıyordum?'), isFalse);
      expect(guard.acilMi('İlacımı içtim mi?'), isFalse);
    });
  });

  test('belirtme hâli eki', () {
    expect(belirtmeHali('Ahmet'), "Ahmet'i");
    expect(belirtmeHali('Ayşe'), "Ayşe'yi");
    expect(belirtmeHali('Umut'), "Umut'u");
    expect(belirtmeHali('Zeynep'), "Zeynep'i");
    expect(belirtmeHali('Doruk'), "Doruk'u");
    expect(belirtmeHali('Banu'), "Banu'yu");
  });

  test('acil numarası ülkeye göre', () {
    expect(acilNumara('TR'), '112');
    expect(acilNumara('us'), '911');
    expect(acilNumara('GB'), '999');
  });
}
