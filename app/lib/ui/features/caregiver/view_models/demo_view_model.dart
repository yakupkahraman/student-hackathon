import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../config/constants.dart';
import '../../../../data/repositories/demo_repository.dart';
import '../../../../di/providers.dart';
import '../../../../di/session.dart';

enum DemoKonumu { ev, carsi, yakin, uzak }

final demoViewModelProvider = NotifierProvider<DemoViewModel, bool>(
  DemoViewModel.new,
);

/// Sahnede demo yönetimi (§11.2). Durum: bir komut çalışıyor mu.
class DemoViewModel extends Notifier<bool> {
  @override
  bool build() => false;

  Future<bool> _calistir(Future<void> Function(String hastaId) islem) async {
    if (state) return false;
    state = true;
    try {
      final hastaId = await ref.read(aktifHastaIdProvider.future);
      if (hastaId == null) return false;
      await islem(hastaId);
      return true;
    } on Exception {
      return false;
    } finally {
      state = false;
    }
  }

  Future<bool> konumaTasi(DemoKonumu hedef) => _calistir((hastaId) {
    final k = switch (hedef) {
      DemoKonumu.ev => DemoKonumlari.ev,
      DemoKonumu.carsi => DemoKonumlari.carsi,
      DemoKonumu.yakin => DemoKonumlari.yakin,
      DemoKonumu.uzak => DemoKonumlari.uzak,
    };
    return ref
        .read(konumRepositoryProvider)
        .ekle(hastaId: hastaId, enlem: k.enlem, boylam: k.boylam, dogruluk: 10);
  });

  Future<bool> saatIleriAl(Duration sure) => _calistir(
    (hastaId) => ref.read(demoRepositoryProvider).saatIleriAl(hastaId, sure),
  );

  Future<bool> senaryo(DemoSenaryo senaryo) => _calistir((hastaId) async {
    await ref.read(demoRepositoryProvider).senaryo(hastaId, senaryo);
    ref
      ..invalidate(ilacKayitlariProvider)
      ..invalidate(refakatcilerProvider);
  });

  Future<bool> sifirla() => _calistir((hastaId) async {
    await ref.read(demoRepositoryProvider).sifirla(hastaId);
    ref
      ..invalidate(ilacKayitlariProvider)
      ..invalidate(takvimProvider);
  });
}
