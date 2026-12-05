import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../data/services/local_notification_service.dart';
import '../../../../di/providers.dart';
import '../../../../di/session.dart';
import '../../../../domain/models/bildirim.dart';
import '../../../../domain/models/hasta.dart';
import '../../../../domain/models/ilac.dart';
import '../../../../domain/models/kayit.dart';
import '../../../../domain/models/konum.dart';
import '../../../../domain/models/notlar.dart';
import '../../../../domain/models/profil.dart';
import '../../../../domain/models/sohbet.dart';

// Durum ---------------------------------------------------------------------------

class DurumOzeti {
  const DurumOzeti({
    required this.hasta,
    required this.simdi,
    required this.ilaclar,
    required this.acikUyarilar,
    this.cihaz,
    this.sonKonum,
    this.acilSuruyor = false,
  });

  final Hasta hasta;
  final DateTime simdi;
  final CihazDurumu? cihaz;
  final Konum? sonKonum;
  final List<IlacGunDurumu> ilaclar;
  final List<Bildirim> acikUyarilar;
  final bool acilSuruyor;
}

final statusViewModelProvider = Provider<AsyncValue<DurumOzeti>>((ref) {
  final hasta = ref.watch(aktifHastaProvider);
  final simdi =
      ref.watch(simdiProvider).value ?? ref.watch(clockProvider).now();
  return hasta.whenData((h) {
    final bugun = DateTime(simdi.year, simdi.month, simdi.day);
    final kayitlar = ref.watch(ilacKayitlariProvider).value ?? const [];
    return DurumOzeti(
      hasta: h,
      simdi: simdi,
      cihaz: ref.watch(cihazDurumuProvider).value,
      sonKonum: ref.watch(konumlarProvider).value?.firstOrNull,
      ilaclar: ilacGunDurumu(
        ref.watch(ilacSaatleriProvider).value ?? const [],
        kayitlar,
        bugun,
      ),
      acikUyarilar: (ref.watch(bildirimlerProvider).value ?? const [])
          .where((b) => b.acik)
          .toList(),
      acilSuruyor: ref.watch(aktifAcilProvider).value != null,
    );
  });
});

List<IlacGunDurumu> ilacGunDurumu(
  List<IlacSaati> saatler,
  List<IlacKaydi> kayitlar,
  DateTime gun,
) => [
  for (final s in saatler)
    IlacGunDurumu(
      saat: s,
      kayit: kayitlar
          .where((k) => k.ilacSaatiId == s.id && k.tarih == gun)
          .firstOrNull,
    ),
];

// Uyarılar --------------------------------------------------------------------------

final alertsViewModelProvider = NotifierProvider<AlertsViewModel, void>(
  AlertsViewModel.new,
);

/// Uyarı komutları; liste `bildirimlerProvider`'dan Realtime ile gelir.
class AlertsViewModel extends Notifier<void> {
  @override
  void build() {}

  Future<bool> ustlen(String id) =>
      _dene(() => ref.read(bildirimRepositoryProvider).ustlen(id));

  Future<bool> goruldu(String id) =>
      _dene(() => ref.read(bildirimRepositoryProvider).goruldu(id));

  Future<bool> geriBildirim(String id, GeriBildirim gb, {String? not}) => _dene(
    () => ref.read(bildirimRepositoryProvider).geriBildirim(id, gb, not: not),
  );
}

final bildirimProvider = Provider.family<Bildirim?, String>(
  (ref, id) => ref
      .watch(bildirimlerProvider)
      .value
      ?.where((b) => b.id == id)
      .firstOrNull,
);

// Harita ----------------------------------------------------------------------------

class HaritaVerisi {
  const HaritaVerisi({
    required this.bolgeler,
    required this.rota,
    this.hasta,
    this.sonKonum,
  });

  final Hasta? hasta;
  final List<GuvenliBolge> bolgeler;

  /// Bugünün konumları, eskiden yeniye.
  final List<Konum> rota;
  final Konum? sonKonum;
}

final mapViewModelProvider = Provider<HaritaVerisi>((ref) {
  final konumlar = ref.watch(konumlarProvider).value ?? const [];
  final bugun = ref.watch(clockProvider).bugun();
  return HaritaVerisi(
    hasta: ref.watch(aktifHastaProvider).value,
    bolgeler: ref.watch(guvenliBolgelerProvider).value ?? const [],
    rota: konumlar
        .where((k) => !k.zaman.isBefore(bugun))
        .toList()
        .reversed
        .toList(),
    sonKonum: konumlar.firstOrNull,
  );
});

// Zaman çizelgesi --------------------------------------------------------------------

enum OlayTuru { uyari, konusma, konum, ilac }

class ZamanOlayi {
  const ZamanOlayi({
    required this.zaman,
    required this.tur,
    required this.metin,
    this.seviye,
  });

  final DateTime zaman;
  final OlayTuru tur;
  final String metin;
  final UyariSeviyesi? seviye;
}

/// Uyarılar, konuşmalar, bölge değişimleri ve ilaçlar tek akışta (§9.5).
final timelineViewModelProvider = Provider<List<ZamanOlayi>>((ref) {
  final bildirimler = ref.watch(bildirimlerProvider).value ?? const [];
  final kayitlar = ref.watch(kayitlarProvider).value ?? const <Kayit>[];
  final konumlar = ref.watch(konumlarProvider).value ?? const <Konum>[];
  final ilacSaatleri = {
    for (final s
        in ref.watch(ilacSaatleriProvider).value ?? const <IlacSaati>[])
      s.id: s,
  };
  final ilacKayitlari = ref.watch(ilacKayitlariProvider).value ?? const [];

  // Yalnızca bölge sınırını geçtiği anlar; her GPS noktası gürültü olur.
  final bolgeDegisimleri = <ZamanOlayi>[];
  final eskidenYeniye = konumlar.reversed.toList();
  for (var i = 1; i < eskidenYeniye.length; i++) {
    final once = eskidenYeniye[i - 1];
    final simdi = eskidenYeniye[i];
    if (once.bolgeIci != simdi.bolgeIci && simdi.bolgeIci != null) {
      bolgeDegisimleri.add(
        ZamanOlayi(
          zaman: simdi.zaman,
          tur: OlayTuru.konum,
          metin: simdi.bolgeIci!
              ? (simdi.bilinenYer ?? '✓')
              : (once.bilinenYer ?? ''),
          seviye: simdi.bolgeIci! ? null : UyariSeviyesi.sari,
        ),
      );
    }
  }

  final olaylar = [
    for (final b in bildirimler)
      ZamanOlayi(
        zaman: b.olusturuldu,
        tur: OlayTuru.uyari,
        metin: b.baslik,
        seviye: b.seviye,
      ),
    for (final k in kayitlar)
      ZamanOlayi(zaman: k.zaman, tur: OlayTuru.konusma, metin: k.transkript),
    for (final k in ilacKayitlari)
      ZamanOlayi(
        zaman: k.alindiZamani,
        tur: OlayTuru.ilac,
        metin: ilacSaatleri[k.ilacSaatiId]?.etiket ?? '',
      ),
    ...bolgeDegisimleri,
  ]..sort((a, b) => b.zaman.compareTo(a.zaman));
  return olaylar;
});

// Sor (refakatçi sohbeti) ------------------------------------------------------------

class SohbetDurumu {
  const SohbetDurumu({
    this.mesajlar = const [],
    this.bekliyor = false,
    this.hata = false,
  });

  final List<SohbetMesaji> mesajlar;
  final bool bekliyor;
  final bool hata;
}

final chatViewModelProvider = NotifierProvider<ChatViewModel, SohbetDurumu>(
  ChatViewModel.new,
);

class ChatViewModel extends Notifier<SohbetDurumu> {
  @override
  SohbetDurumu build() => const SohbetDurumu();

  bool get kullanilabilir => ref.read(sohbetRepositoryProvider).kullanilabilir;

  Future<void> gonder(String metin) async {
    if (metin.trim().isEmpty || state.bekliyor) return;
    final zaman = ref.read(clockProvider).now();
    state = SohbetDurumu(
      mesajlar: [
        ...state.mesajlar,
        SohbetMesaji(
          gonderen: KullaniciRolu.refakatci,
          metin: metin,
          zaman: zaman,
        ),
      ],
      bekliyor: true,
    );
    try {
      final cevap = await ref
          .read(sohbetRepositoryProvider)
          .gonder(rol: KullaniciRolu.refakatci, metin: metin, zaman: zaman);
      state = SohbetDurumu(
        mesajlar: [
          ...state.mesajlar,
          SohbetMesaji(gonderen: null, metin: cevap.ekranMetni, zaman: zaman),
        ],
      );
    } on Exception {
      state = SohbetDurumu(mesajlar: state.mesajlar, hata: true);
    }
  }
}

// İlaç / takvim / not / mesaj / rapor komutları ------------------------------------------

final careViewModelProvider = NotifierProvider<CareViewModel, void>(
  CareViewModel.new,
);

/// Refakatçinin veri giren komutları. Okuma tarafı `di/session.dart`'taki provider'lardan gelir.
class CareViewModel extends Notifier<void> {
  @override
  void build() {}

  Future<String?> _hastaId() => ref.read(aktifHastaIdProvider.future);
  String? get _benimId => ref.read(authRepositoryProvider).kullaniciId;

  Future<IlacAlindiSonucu?> ilacVerdim(String ilacSaatiId) async {
    try {
      final sonuc = await ref
          .read(ilacRepositoryProvider)
          .alindi(ilacSaatiId, IlacKaynagi.refakatci);
      ref.invalidate(ilacKayitlariProvider);
      return sonuc;
    } on Exception {
      return null;
    }
  }

  Future<bool> takvimEkle({
    required String baslik,
    required DateTime baslangic,
    String? yerAdi,
  }) => _dene(() async {
    await ref
        .read(takvimRepositoryProvider)
        .ekle(
          hastaId: (await _hastaId())!,
          ekleyenId: _benimId!,
          ekleyenRol: KullaniciRolu.refakatci,
          baslik: baslik,
          baslangic: baslangic,
          yerAdi: yerAdi,
        );
    ref.invalidate(takvimProvider);
  });

  Future<bool> takvimSil(String id) => _dene(() async {
    await ref.read(takvimRepositoryProvider).sil(id);
    ref.invalidate(takvimProvider);
  });

  Future<bool> notEkle(String metin) => _dene(() async {
    await ref
        .read(notRepositoryProvider)
        .ekle(hastaId: (await _hastaId())!, yazanId: _benimId!, metin: metin);
    ref.invalidate(notlarProvider);
  });

  Future<bool> mesajBirak(String metin) => _dene(
    () async => ref
        .read(mesajRepositoryProvider)
        .gonder(hastaId: (await _hastaId())!, yazanId: _benimId!, metin: metin),
  );

  Future<bool> raporOlustur() => _dene(() async {
    await ref.read(raporRepositoryProvider).olustur((await _hastaId())!);
    ref.invalidate(raporlarProvider);
  });
}

final notlarProvider = FutureProvider<List<HastaNotu>>((ref) async {
  final repo = ref.watch(notRepositoryProvider);
  final hastaId = await ref.watch(aktifHastaIdProvider.future);
  return hastaId == null ? const [] : repo.liste(hastaId);
});

final mesajlarProvider = StreamProvider<List<RefakatciMesaji>>((ref) {
  final repo = ref.watch(mesajRepositoryProvider);
  return Stream.fromFuture(ref.watch(aktifHastaIdProvider.future))
      .asyncExpand((id) => id == null ? const Stream.empty() : repo.izle(id));
});

final raporlarProvider = FutureProvider<List<Rapor>>((ref) async {
  final repo = ref.watch(raporRepositoryProvider);
  final hastaId = await ref.watch(aktifHastaIdProvider.future);
  return hastaId == null ? const [] : repo.liste(hastaId);
});

Future<bool> _dene(Future<void> Function() islem) async {
  try {
    await islem();
    return true;
  } on Exception {
    return false;
  }
}

// Uyarı izleyici ----------------------------------------------------------------------

/// Uygulama açıkken gelen turuncu/kırmızı uyarıları yerel bildirim olarak gösterir (FCM yerine).
final alertWatcherProvider = Provider<void>((ref) {
  final bildirimServisi = ref.watch(localNotificationServiceProvider);
  final gorulen = <String>{};
  var ilk = true;
  unawaited(bildirimServisi.hazirla().then((_) => bildirimServisi.izinIste()));
  unawaited(ref.read(sohbetRepositoryProvider).servisiUyandir());

  ref.listen(bildirimlerProvider, (_, next) {
    final liste = next.value;
    if (liste == null) return;
    if (ilk) {
      ilk = false;
      gorulen.addAll(liste.map((b) => b.id));
      return;
    }
    for (final b in liste.where((b) => !gorulen.contains(b.id))) {
      gorulen.add(b.id);
      if (!b.seviye.enAz(UyariSeviyesi.turuncu) || !b.acik) continue;
      unawaited(
        bildirimServisi.goster(
          id: b.id.hashCode,
          baslik: b.baslik,
          metin: b.metin,
          kanal: b.seviye == UyariSeviyesi.kirmizi
              ? BildirimKanali.acil
              : BildirimKanali.uyari,
        ),
      );
    }
  }, fireImmediately: true);
});
