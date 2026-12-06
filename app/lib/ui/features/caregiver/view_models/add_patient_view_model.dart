import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../config/constants.dart';
import '../../../../di/providers.dart';
import '../../../../di/session.dart';
import '../../../../domain/models/hasta.dart';

enum HastaEkleDurumu { form, gonderiliyor, eksik, hata, kodHazir }

class HastaEkleState {
  const HastaEkleState(this.durum, {this.kod, this.ilkAd});

  final HastaEkleDurumu durum;

  /// Yalnızca [HastaEkleDurumu.kodHazir] ile dolu.
  final String? kod;

  /// Kodu kime vereceğini hatırlatmak için; takma ad gizlilik içindir, hitap ilk addır.
  final String? ilkAd;
}

final addPatientViewModelProvider =
    NotifierProvider.autoDispose<AddPatientViewModel, HastaEkleState>(
      AddPatientViewModel.new,
    );

class AddPatientViewModel extends Notifier<HastaEkleState> {
  Timer? _kontrol;

  @override
  HastaEkleState build() {
    ref.onDispose(() => _kontrol?.cancel());
    return const HastaEkleState(HastaEkleDurumu.form);
  }

  Future<void> kodOlustur({
    required String gercekAd,
    required String takmaAd,
    required Evre evre,
  }) async {
    final ad = gercekAd.trim();
    final takmaAdi = takmaAd.trim();
    if (ad.isEmpty || takmaAdi.isEmpty) {
      state = const HastaEkleState(HastaEkleDurumu.eksik);
      return;
    }
    state = const HastaEkleState(HastaEkleDurumu.gonderiliyor);
    try {
      final kod = await ref
          .read(hastaRepositoryProvider)
          .davetOlustur(gercekAd: ad, takmaAd: takmaAdi, evre: evre);
      state = HastaEkleState(
        HastaEkleDurumu.kodHazir,
        kod: kod,
        ilkAd: ad.split(' ').first,
      );
      _baglantiyiBekle();
    } on Exception {
      state = const HastaEkleState(HastaEkleDurumu.hata);
    }
  }

  void yeniKod() {
    _kontrol?.cancel();
    state = const HastaEkleState(HastaEkleDurumu.form);
  }

  /// Bağlantı tablosu Realtime'da değil; hasta kodu girince refakatçi ekranı kendiliğinden
  /// geçsin diye bağlı hasta aralıkla yeniden sorulur. Hasta gelince kabuk bu ekranı kapatır.
  void _baglantiyiBekle() {
    _kontrol?.cancel();
    _kontrol = Timer.periodic(
      Sureler.baglantiKontrol,
      (_) => ref.invalidate(aktifHastaIdProvider),
    );
  }
}
