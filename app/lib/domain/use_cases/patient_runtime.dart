import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../config/constants.dart';
import '../../config/env.dart';
import '../../di/providers.dart';
import '../../di/session.dart';

/// Hasta cihazının arka plan görevleri: heartbeat (K11), yerel ilaç/plan hatırlatmaları
/// ve isteğe bağlı GPS. Hayati kararlar sunucuda; burası yalnızca sinyal üretir.
final patientRuntimeProvider = Provider<void>((ref) {
  final hastaRepo = ref.watch(hastaRepositoryProvider);
  final bildirim = ref.watch(localNotificationServiceProvider);
  final pil = ref.watch(batteryServiceProvider);
  final konum = ref.watch(locationServiceProvider);
  final konumRepo = ref.watch(konumRepositoryProvider);
  final l10n = ref.watch(l10nProvider);

  var bildirimIzni = false;
  var konumIzni = false;

  Future<void> heartbeat() async {
    try {
      await hastaRepo.heartbeat(
        pil: await pil.seviye(),
        konumIzni: konumIzni,
        bildirimIzni: bildirimIzni,
      );
    } on Exception {
      // Sinyal gitmezse sunucu K11 ile fark eder; burada yapacak bir şey yok.
    }
  }

  Future<void> konumGonder() async {
    final hastaId = ref.read(aktifHastaIdProvider).value;
    if (hastaId == null) return;
    try {
      final olcum = await konum.mevcutKonum();
      if (olcum == null) return;
      await konumRepo.ekle(
        hastaId: hastaId,
        enlem: olcum.enlem,
        boylam: olcum.boylam,
        dogruluk: olcum.dogruluk,
      );
    } on Exception {
      return;
    }
  }

  Future<void> basla() async {
    final hasta = await ref.read(aktifHastaProvider.future);
    await bildirim.hazirla(saatDilimi: hasta.saatDilimi);
    bildirimIzni = await bildirim.izinIste();
    if (Env.gercekKonumTakibi) konumIzni = await konum.izinVarMi();
    await heartbeat();
  }

  unawaited(basla());
  unawaited(ref.read(sohbetRepositoryProvider).servisiUyandir());
  final timerlar = [
    Timer.periodic(Sureler.heartbeat, (_) => heartbeat()),
    if (Env.gercekKonumTakibi)
      Timer.periodic(Sureler.konumOrnekleme, (_) => konumGonder()),
  ];
  ref.onDispose(() {
    for (final t in timerlar) {
      t.cancel();
    }
  });

  // İlaç saatleri değişince günlük hatırlatmalar yeniden kurulur.
  ref.listen(ilacSaatleriProvider, (_, next) async {
    final saatler = next.value;
    if (saatler == null) return;
    try {
      await bildirim.planlilariTemizle();
      for (final (i, s) in saatler.indexed) {
        await bildirim.gunlukPlanla(
          id: 1000 + i,
          saat: s.saat,
          baslik: l10n.reminderMedTitle,
          metin: l10n.reminderMedBody(s.etiket),
        );
      }
      final plan = ref.read(takvimProvider).value ?? const [];
      for (final (i, p) in plan.take(20).indexed) {
        await bildirim.birKezPlanla(
          id: 2000 + i,
          zaman: p.baslangic.subtract(const Duration(minutes: 30)),
          baslik: l10n.reminderPlanTitle,
          metin: l10n.reminderPlanBody(Bicim24.saat(p.baslangic), p.baslik),
        );
      }
    } on Exception {
      return;
    }
  }, fireImmediately: true);
});

/// Bildirim metni için intl'siz basit saat biçimi (UI katmanına bağımlı olmamak için).
abstract final class Bicim24 {
  static String saat(DateTime z) =>
      '${z.hour.toString().padLeft(2, '0')}:${z.minute.toString().padLeft(2, '0')}';
}
