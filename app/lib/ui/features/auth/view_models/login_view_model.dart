import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../di/providers.dart';

enum GirisDurumu { bos, gonderiliyor, hata }

final loginViewModelProvider = NotifierProvider<LoginViewModel, GirisDurumu>(
  LoginViewModel.new,
);

class LoginViewModel extends Notifier<GirisDurumu> {
  @override
  GirisDurumu build() => GirisDurumu.bos;

  /// Başarılı girişte yönlendirmeyi router profil değişiminden yapar.
  Future<void> girisYap(String eposta, String sifre) async {
    state = GirisDurumu.gonderiliyor;
    try {
      await ref
          .read(authRepositoryProvider)
          .girisYap(eposta: eposta.trim(), sifre: sifre);
      state = GirisDurumu.bos;
    } on Exception {
      state = GirisDurumu.hata;
    }
  }

  Future<void> cikisYap() => ref.read(authRepositoryProvider).cikisYap();
}
