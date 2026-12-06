import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../config/constants.dart';
import '../../../../di/providers.dart';

enum KayitDurumu {
  bos,
  gonderiliyor,
  eksikBilgi,
  kisaSifre,
  hata,
  onayBekliyor,
}

class KayitState {
  const KayitState(this.durum, {this.eposta});

  final KayitDurumu durum;

  /// Onay bağlantısının gönderildiği adres; yalnızca [KayitDurumu.onayBekliyor] ile dolu.
  final String? eposta;
}

/// Ekrandan çıkınca sıfırlanır; tekrar açıldığında eski onay mesajı görünmesin.
final signupViewModelProvider =
    NotifierProvider.autoDispose<SignupViewModel, KayitState>(
      SignupViewModel.new,
    );

class SignupViewModel extends Notifier<KayitState> {
  @override
  KayitState build() => const KayitState(KayitDurumu.bos);

  /// Oturum hemen açılırsa yönlendirmeyi router profil değişiminden yapar.
  Future<void> kayitOl({
    required String ad,
    required String telefon,
    required String eposta,
    required String sifre,
  }) async {
    final temizAd = ad.trim();
    final temizEposta = eposta.trim();
    // Hasta ekranındaki "ara" düğmesi bu numarayı arar; boşken düğme çalışmaz.
    final temizTelefon = telefon.replaceAll(RegExp(r'[\s()-]'), '');
    if (temizAd.isEmpty ||
        temizTelefon.isEmpty ||
        temizEposta.isEmpty ||
        sifre.isEmpty) {
      state = const KayitState(KayitDurumu.eksikBilgi);
      return;
    }
    if (sifre.length < sifreMinUzunluk) {
      state = const KayitState(KayitDurumu.kisaSifre);
      return;
    }

    state = const KayitState(KayitDurumu.gonderiliyor);
    try {
      final oturumAcildi = await ref
          .read(authRepositoryProvider)
          .kayitOl(
            ad: temizAd,
            telefon: temizTelefon,
            eposta: temizEposta,
            sifre: sifre,
          );
      state = oturumAcildi
          ? const KayitState(KayitDurumu.bos)
          : KayitState(KayitDurumu.onayBekliyor, eposta: temizEposta);
    } on Exception {
      state = const KayitState(KayitDurumu.hata);
    }
  }
}
