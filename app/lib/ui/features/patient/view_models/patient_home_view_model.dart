import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../config/constants.dart';
import '../../../../di/providers.dart';
import '../../../../di/session.dart';
import '../../../../domain/models/acil_olay.dart';
import '../../../../domain/models/hasta.dart';
import '../../../../domain/models/hasta_ciktisi.dart';
import '../../../../domain/models/ilac.dart';
import '../../../../domain/models/profil.dart';
import '../../../../domain/models/sohbet.dart';
import '../../../../domain/models/takvim_ogesi.dart';
import '../../../../utils/turkce.dart';

/// Hasta ekranının içerik alanında ne gösterildiği. Düzen sabit; yalnızca bu değişir (§9.4).
sealed class HastaIcerigi {
  const HastaIcerigi();
}

class Karsilama extends HastaIcerigi {
  const Karsilama();
}

class Dinleniyor extends HastaIcerigi {
  const Dinleniyor(this.metin);
  final String metin;
}

class Dusunuyor extends HastaIcerigi {
  const Dusunuyor(this.soru);
  final String soru;
}

class Cevap extends HastaIcerigi {
  const Cevap(this.metin);
  final String metin;
}

/// Kural motorunun ya da AI'nin hastaya gönderdiği çıktı (mesaj, hatırlatma, sakinleştirme).
class Duyuru extends HastaIcerigi {
  const Duyuru(this.cikti);
  final HastaCiktisi cikti;
}

class IlacKaydedildi extends HastaIcerigi {
  const IlacKaydedildi({required this.saat, required this.sonuc});
  final IlacSaati saat;
  final IlacAlindiSonucu sonuc;
}

enum HastaHatasi { aiYok, mikrofonYok }

class HastaHata extends HastaIcerigi {
  const HastaHata(this.tur);
  final HastaHatasi tur;
}

/// Sohbet geçmişinin bir satırı. Ekranda baloncuk olarak çizilir.
class SohbetBalonu {
  const SohbetBalonu({required this.hastadan, required this.metin});
  final bool hastadan;
  final String metin;
}

/// Açık acil olay varsa içerik alanını o belirler.
enum AcilGorunum { iyiMisin, yardimGeliyor, yardimSorusu, aramaEkrani }

class PatientHomeState {
  const PatientHomeState({
    required this.simdi,
    required this.icerik,
    this.hasta,
    this.siradakiPlan,
    this.refakatci,
    this.acil,
    this.bekleyenIlac,
    this.bugunIlaclari = const [],
    this.dinliyor = false,
    this.balonlar = const [],
  });

  final Hasta? hasta;
  final DateTime simdi;
  final TakvimOgesi? siradakiPlan;
  final HastaIcerigi icerik;
  final Refakatci? refakatci;
  final AcilOlay? acil;
  final IlacSaati? bekleyenIlac;
  final List<IlacGunDurumu> bugunIlaclari;
  final bool dinliyor;

  /// Eskiden yeniye. Boşsa karşılama gösterilir.
  final List<SohbetBalonu> balonlar;

  AcilGorunum? get acilGorunum => switch (acil?.adim) {
    null || AcilAdimi.kapandi => null,
    AcilAdimi.dogrulama => AcilGorunum.iyiMisin,
    AcilAdimi.refakatci1 || AcilAdimi.refakatci2 => AcilGorunum.yardimGeliyor,
    AcilAdimi.hastaSorusu => AcilGorunum.yardimSorusu,
    AcilAdimi.aramaEkrani => AcilGorunum.aramaEkrani,
  };
}

/// Kullanıcı etkileşiminden doğan durum. Sunucu verisinden bağımsız tutulur ki
/// saat tikleri ve Realtime güncellemeleri ekrandaki cevabı sıfırlamasın.
class HastaEtkilesimi {
  const HastaEtkilesimi({
    this.icerik = const Karsilama(),
    this.dinliyor = false,
    this.balonlar = const [],
  });

  final HastaIcerigi icerik;
  final bool dinliyor;
  final List<SohbetBalonu> balonlar;
}

/// Ekranın tamamı: sunucu verisi + etkileşim.
final patientHomeStateProvider = Provider<PatientHomeState>((ref) {
  final etkilesim = ref.watch(patientHomeViewModelProvider);
  final simdi =
      ref.watch(simdiProvider).value ?? ref.watch(clockProvider).now();
  final refakatcilar = ref.watch(refakatcilerProvider).value ?? const [];
  final ilacSaatleri = ref.watch(ilacSaatleriProvider).value ?? const [];
  final ilacKayitlari = ref.watch(ilacKayitlariProvider).value ?? const [];
  return PatientHomeState(
    hasta: ref.watch(aktifHastaProvider).value,
    simdi: simdi,
    siradakiPlan: siradakiPlan(
      ref.watch(takvimProvider).value ?? const [],
      simdi,
    ),
    refakatci: refakatcilar.firstOrNull,
    acil: ref.watch(aktifAcilProvider).value,
    bekleyenIlac: bekleyenIlac(ilacSaatleri, ilacKayitlari, simdi),
    bugunIlaclari: ilacGunDurumu(
      ilacSaatleri,
      ilacKayitlari,
      DateTime(simdi.year, simdi.month, simdi.day),
    ),
    icerik: etkilesim.icerik,
    dinliyor: etkilesim.dinliyor,
    balonlar: etkilesim.balonlar,
  );
});

final patientHomeViewModelProvider =
    NotifierProvider<PatientHomeViewModel, HastaEtkilesimi>(
      PatientHomeViewModel.new,
    );

class PatientHomeViewModel extends Notifier<HastaEtkilesimi> {
  Timer? _araCumle;
  final Set<String> _gorulenCiktilar = {};
  bool _ciktilarYuklendi = false;

  HastaIcerigi get _icerik => state.icerik;
  bool get _dinliyor => state.dinliyor;
  set _dinliyor(bool deger) => state = HastaEtkilesimi(
    icerik: state.icerik,
    dinliyor: deger,
    balonlar: state.balonlar,
  );

  // patientHomeStateProvider bu Notifier'ı izlediği için buradan okunamaz (Riverpod döngü hatası);
  // komutlar aynı veriyi kaynak provider'lardan alır.
  Refakatci? get _refakatci =>
      ref.read(refakatcilerProvider).value?.firstOrNull;
  AcilOlay? get _acil => ref.read(aktifAcilProvider).value;
  IlacSaati? get _bekleyenIlac => bekleyenIlac(
    ref.read(ilacSaatleriProvider).value ?? const [],
    ref.read(ilacKayitlariProvider).value ?? const [],
    ref.read(clockProvider).now(),
  );

  @override
  HastaEtkilesimi build() {
    ref.onDispose(() => _araCumle?.cancel());
    // listen yeniden build tetiklemez; bu Notifier hiçbir şeyi watch etmez.
    ref.listen(
      hastaCiktilariProvider,
      (_, next) => next.whenData(_ciktilarGeldi),
      fireImmediately: true,
    );
    // Acil sırasında gelen "Yardım geliyor" gibi duyurular olay kapanınca yanıltıcı olur.
    ref.listen(aktifAcilProvider, (onceki, simdiki) {
      bool acikMi(AcilOlay? o) => o != null && o.adim != AcilAdimi.kapandi;
      if (acikMi(onceki?.value) &&
          !acikMi(simdiki.value) &&
          _icerik is Duyuru) {
        _goster(const Karsilama());
      }
    });
    return const HastaEtkilesimi();
  }

  void _goster(HastaIcerigi icerik, {String? seslendir}) {
    state = HastaEtkilesimi(
      icerik: icerik,
      dinliyor: state.dinliyor,
      balonlar: state.balonlar,
    );
    if (seslendir != null) {
      unawaited(ref.read(ttsServiceProvider).konus(seslendir));
    }
  }

  /// Hafızası zayıf biri için uzun geçmiş kafa karıştırır; yalnızca son birkaç tur tutulur.
  void _balonEkle(SohbetBalonu balon) {
    final balonlar = [...state.balonlar, balon];
    state = HastaEtkilesimi(
      icerik: state.icerik,
      dinliyor: state.dinliyor,
      balonlar: balonlar.length > sohbetBalonSiniri
          ? balonlar.sublist(balonlar.length - sohbetBalonSiniri)
          : balonlar,
    );
  }

  // Konuşma ---------------------------------------------------------------------

  Future<void> konusDugmesi() async {
    final speech = ref.read(speechServiceProvider);
    if (_dinliyor) {
      await speech.durdur();
      return;
    }
    await ref.read(ttsServiceProvider).sus();
    if (!await speech.hazirla()) {
      _goster(
        const HastaHata(HastaHatasi.mikrofonYok),
        seslendir: ref.read(l10nProvider).patientMicError,
      );
      return;
    }
    _dinliyor = true;
    _goster(const Dinleniyor(''));

    var gonderildi = false;
    await speech.dinle(
      onSonuc: (metin, son) {
        _goster(Dinleniyor(metin));
        if (son && !gonderildi) {
          gonderildi = true;
          unawaited(metinGonder(metin));
        }
      },
      onBitti: () {
        if (!_dinliyor) return;
        _dinliyor = false;
        if (!gonderildi) {
          final icerik = _icerik;
          final yarim = icerik is Dinleniyor ? icerik.metin : '';
          if (yarim.trim().isEmpty) {
            _goster(const Karsilama());
          } else {
            gonderildi = true;
            unawaited(metinGonder(yarim));
          }
        }
      },
    );
  }

  /// STT metnini önce cihazdaki anahtar kelime korumasından (K2), sonra AI'den geçirir.
  Future<void> metinGonder(String metin) async {
    _dinliyor = false;
    if (metin.trim().isEmpty) {
      _goster(const Karsilama());
      return;
    }
    final l10n = ref.read(l10nProvider);

    if (ref.read(keywordGuardProvider).acilMi(metin)) {
      unawaited(
        ref
            .read(acilRepositoryProvider)
            .baslat(AcilTetikleyici.anahtarKelime, kanit: {'metin': metin})
            .catchError((_) {}),
      );
    }

    _balonEkle(SohbetBalonu(hastadan: true, metin: metin));
    _goster(Dusunuyor(metin));
    _araCumle?.cancel();
    _araCumle = Timer(Sureler.araCumle, () {
      if (_icerik is Dusunuyor) {
        unawaited(
          ref.read(ttsServiceProvider).konus(l10n.patientThinkingFiller),
        );
      }
    });

    try {
      final cevap = await ref
          .read(sohbetRepositoryProvider)
          .gonder(
            rol: KullaniciRolu.hasta,
            metin: metin,
            zaman: ref.read(clockProvider).now(),
          );
      _araCumle?.cancel();
      _balonEkle(SohbetBalonu(hastadan: false, metin: cevap.ekranMetni));
      _goster(Cevap(cevap.ekranMetni), seslendir: cevap.konusmaMetni);
      // `acil_basladi` için ayrıca iş yok: acil olay Realtime ile gelip içerik alanını değiştirir.
      for (final eylem in cevap.eylemler.whereType<AraEylemi>()) {
        if (eylem.telefon case final telefon?) {
          unawaited(ref.read(phoneServiceProvider).ara(telefon));
        }
      }
      // Sohbet ilaç kaydı yazmış olabilir ("içtim").
      ref.invalidate(ilacKayitlariProvider);
    } on Exception {
      _araCumle?.cancel();
      final ad = _refakatci?.kisaAd;
      final mesaj = ad == null
          ? l10n.patientAiErrorNoContact
          : l10n.patientAiError(belirtmeHali(ad));
      _goster(const HastaHata(HastaHatasi.aiYok), seslendir: mesaj);
    }
  }

  // Kural motoru / AI çıktıları ----------------------------------------------------------

  void _ciktilarGeldi(List<HastaCiktisi> ciktilar) {
    // İlk yüklemede eski çıktılar tekrar okunmasın.
    if (!_ciktilarYuklendi) {
      _ciktilarYuklendi = true;
      _gorulenCiktilar.addAll(ciktilar.map((c) => c.id));
      return;
    }
    final yeniler = ciktilar
        .where((c) => !_gorulenCiktilar.contains(c.id))
        .toList();
    _gorulenCiktilar.addAll(yeniler.map((c) => c.id));
    // "İyi misin?" sorusunu acil görünümü olayın adımından gösterir; olay kapanmışsa anlamsızdır.
    yeniler.removeWhere((c) => c.tur == CiktiTuru.iyiMisin);
    if (yeniler.isEmpty) return;

    final enYeni = yeniler.first;
    _goster(Duyuru(enYeni), seslendir: enYeni.metin);
    unawaited(
      ref
          .read(acilRepositoryProvider)
          .ciktiOkundu(enYeni.id)
          .catchError((_) {}),
    );
  }

  // Acil -----------------------------------------------------------------------------

  Future<bool> acilBaslat() => _dene(
    () => ref.read(acilRepositoryProvider).baslat(AcilTetikleyici.buton),
  );

  Future<bool> iyiMisinCevapla({required bool iyi}) async {
    final olay = _acil;
    if (olay == null) return false;
    return _dene(
      () => ref.read(acilRepositoryProvider).iyiMisinCevapla(olay.id, iyi: iyi),
    );
  }

  Future<bool> acilYardimAra() async {
    final olay = _acil;
    if (olay == null) return false;
    return _dene(() => ref.read(acilRepositoryProvider).yardimAra(olay.id));
  }

  Future<void> cikisYap() => ref.read(authRepositoryProvider).cikisYap();

  Future<bool> refakatciyiAra() async {
    final telefon = _refakatci?.telefon;
    if (telefon == null) return false;
    return ref.read(phoneServiceProvider).ara(telefon);
  }

  // İlaç -----------------------------------------------------------------------------

  Future<bool> ilacIctim() async {
    final saat = _bekleyenIlac;
    if (saat == null) return false;
    try {
      final sonuc = await ref
          .read(ilacRepositoryProvider)
          .alindi(saat.id, IlacKaynagi.hastaButon);
      ref.invalidate(ilacKayitlariProvider);
      final l10n = ref.read(l10nProvider);
      _goster(
        IlacKaydedildi(saat: saat, sonuc: sonuc),
        seslendir: sonuc.zatenAlindi
            ? l10n.patientMedAlreadyTaken(saat.etiket, _saat(sonuc.zaman))
            : l10n.patientMedSaved(saat.etiket),
      );
      return true;
    } on Exception {
      return false;
    }
  }

  Future<bool> _dene(Future<void> Function() islem) async {
    try {
      await islem();
      return true;
    } on Exception {
      return false;
    }
  }

  static String _saat(DateTime z) =>
      '${z.hour.toString().padLeft(2, '0')}:${z.minute.toString().padLeft(2, '0')}';
}

// Saf hesaplar (test edilebilir) ---------------------------------------------

/// Yalnızca bugün ve sıradaki plan gösterilir (§9.4).
TakvimOgesi? siradakiPlan(List<TakvimOgesi> plan, DateTime simdi) {
  return plan
      .where(
        (p) =>
            (p.bitis ?? p.baslangic).isAfter(simdi) &&
            p.baslangic.year == simdi.year &&
            p.baslangic.month == simdi.month &&
            p.baslangic.day == simdi.day,
      )
      .firstOrNull;
}

/// "İçtim" düğmesi: saati ±90 dk içinde olup bugün teyit edilmemiş ilaç.
IlacSaati? bekleyenIlac(
  List<IlacSaati> saatler,
  List<IlacKaydi> kayitlar,
  DateTime simdi,
) {
  final bugun = DateTime(simdi.year, simdi.month, simdi.day);
  for (final saat in saatler) {
    final fark = simdi.difference(saat.saat.gunde(simdi)).inMinutes;
    if (fark < -90 || fark > 90) continue;
    final alindi = kayitlar.any(
      (k) => k.ilacSaatiId == saat.id && k.tarih == bugun,
    );
    if (!alindi) return saat;
  }
  return null;
}
