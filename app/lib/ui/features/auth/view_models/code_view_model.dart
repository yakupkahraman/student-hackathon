import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../config/constants.dart';
import '../../../../data/repositories/auth_repository.dart';
import '../../../../di/providers.dart';
import '../../../../di/session.dart';

enum KodDurumu { bos, gonderiliyor, eksik, gecersiz, hata }

final codeViewModelProvider =
    NotifierProvider.autoDispose<CodeViewModel, KodDurumu>(CodeViewModel.new);

class CodeViewModel extends Notifier<KodDurumu> {
  @override
  KodDurumu build() => KodDurumu.bos;

  /// Başarılı bağlantıda yönlendirmeyi router profil değişiminden yapar.
  Future<void> baglan(String kod) async {
    final temiz = kod.trim();
    if (temiz.length != baglantiKoduUzunluk) {
      state = KodDurumu.eksik;
      return;
    }
    state = KodDurumu.gonderiliyor;
    try {
      await ref.read(authRepositoryProvider).kodlaBaglan(temiz);
      // Anonim oturum açılınca profil bir kez boş yüklendi; satırlar artık yazıldı.
      ref.invalidate(profilProvider);
      state = KodDurumu.bos;
    } on GecersizKodHatasi {
      state = KodDurumu.gecersiz;
    } on Exception {
      state = KodDurumu.hata;
    }
  }
}
