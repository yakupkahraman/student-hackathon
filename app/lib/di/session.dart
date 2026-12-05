import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../config/constants.dart';
import '../domain/clock.dart';
import '../domain/models/acil_olay.dart';
import '../domain/models/bildirim.dart';
import '../domain/models/hasta.dart';
import '../domain/models/hasta_ciktisi.dart';
import '../domain/models/ilac.dart';
import '../domain/models/kayit.dart';
import '../domain/models/konum.dart';
import '../domain/models/profil.dart';
import '../domain/models/takvim_ogesi.dart';
import 'providers.dart';

// Oturuma bağlı, birden çok ekranın paylaştığı veri akışları.
// Her biri tek bir repository çağrısının ince sarmalayıcısıdır; ekrana özgü mantık ViewModel'lerde.

final authStateProvider = StreamProvider<AuthState>(
  (ref) => ref.watch(authRepositoryProvider).degisiklikler,
);

/// Oturum açık değilse `null`.
final profilProvider = FutureProvider<Profil?>((ref) async {
  final repo = ref.watch(authRepositoryProvider);
  final session = ref.watch(authStateProvider).value?.session;
  if (session == null) return null;
  return repo.profil(session.user.id);
});

final aktifHastaIdProvider = FutureProvider<String?>((ref) async {
  final repo = ref.watch(hastaRepositoryProvider);
  final profil = await ref.watch(profilProvider.future);
  if (profil == null) return null;
  return repo.bagliHastaId(profil);
});

/// Oturumun hastasına bağlı akış; hasta yoksa hiç değer üretmez.
/// `ref.watch` bilerek senkron çağrılır: Riverpod'da await sonrası watch güvenilir değil.
Stream<T> _hastaliAkis<T>(
  Ref ref,
  Stream<T> Function(String hastaId) olustur,
) => Stream.fromFuture(ref.watch(aktifHastaIdProvider.future)).asyncExpand(
  (hastaId) => hastaId == null ? const Stream.empty() : olustur(hastaId),
);

final aktifHastaProvider = StreamProvider<Hasta>(
  (ref) => _hastaliAkis(ref, ref.watch(hastaRepositoryProvider).izle),
);

final clockProvider = Provider<Clock>(
  (ref) => Clock(
    ref.watch(aktifHastaProvider).value?.demoSaatFarki ?? Duration.zero,
  ),
);

/// Ekrandaki saatler için periyodik "şimdi".
final simdiProvider = StreamProvider<DateTime>((ref) {
  final clock = ref.watch(clockProvider);
  return Stream<DateTime>.periodic(
    Sureler.saatTiki,
    (_) => clock.now(),
  ).startWith(clock.now());
});

final refakatcilerProvider = FutureProvider<List<Refakatci>>((ref) async {
  final repo = ref.watch(hastaRepositoryProvider);
  final hastaId = await ref.watch(aktifHastaIdProvider.future);
  if (hastaId == null) return const [];
  return repo.refakatciler(hastaId);
});

final hastaProfiliProvider = FutureProvider<Profil?>((ref) async {
  final repo = ref.watch(hastaRepositoryProvider);
  final hasta = await ref.watch(aktifHastaProvider.future);
  return repo.hastaProfili(hasta.userId);
});

final bildirimlerProvider = StreamProvider<List<Bildirim>>(
  (ref) => _hastaliAkis(ref, ref.watch(bildirimRepositoryProvider).izle),
);

final aktifAcilProvider = StreamProvider<AcilOlay?>(
  (ref) => _hastaliAkis(ref, ref.watch(acilRepositoryProvider).aktifIzle),
);

final hastaCiktilariProvider = StreamProvider<List<HastaCiktisi>>(
  (ref) => _hastaliAkis(ref, ref.watch(acilRepositoryProvider).ciktilariIzle),
);

final konumlarProvider = StreamProvider<List<Konum>>(
  (ref) => _hastaliAkis(ref, ref.watch(konumRepositoryProvider).izle),
);

final kayitlarProvider = StreamProvider<List<Kayit>>(
  (ref) => _hastaliAkis(ref, ref.watch(kayitRepositoryProvider).izle),
);

final cihazDurumuProvider = StreamProvider<CihazDurumu?>(
  (ref) => _hastaliAkis(ref, ref.watch(hastaRepositoryProvider).cihazIzle),
);

final guvenliBolgelerProvider = FutureProvider<List<GuvenliBolge>>((ref) async {
  final repo = ref.watch(hastaRepositoryProvider);
  final hastaId = await ref.watch(aktifHastaIdProvider.future);
  if (hastaId == null) return const [];
  return repo.guvenliBolgeler(hastaId);
});

final ilacSaatleriProvider = FutureProvider<List<IlacSaati>>((ref) async {
  final repo = ref.watch(ilacRepositoryProvider);
  final hastaId = await ref.watch(aktifHastaIdProvider.future);
  if (hastaId == null) return const [];
  return repo.saatler(hastaId);
});

/// Son 7 günün ilaç kayıtları. İlaç kaydı yazan her komut bunu yeniler (tablo Realtime'da değil).
final ilacKayitlariProvider = FutureProvider<List<IlacKaydi>>((ref) async {
  final repo = ref.watch(ilacRepositoryProvider);
  final bugun = ref.watch(clockProvider).bugun();
  final hastaId = await ref.watch(aktifHastaIdProvider.future);
  if (hastaId == null) return const [];
  return repo.kayitlar(
    hastaId,
    baslangic: bugun.subtract(const Duration(days: 7)),
    bitis: bugun,
  );
});

final takvimProvider = FutureProvider<List<TakvimOgesi>>((ref) async {
  final repo = ref.watch(takvimRepositoryProvider);
  final bugun = ref.watch(clockProvider).bugun();
  final hastaId = await ref.watch(aktifHastaIdProvider.future);
  if (hastaId == null) return const [];
  return repo.yaklasanlar(hastaId, baslangic: bugun);
});

extension _StartWith<T> on Stream<T> {
  Stream<T> startWith(T ilk) async* {
    yield ilk;
    yield* this;
  }
}
