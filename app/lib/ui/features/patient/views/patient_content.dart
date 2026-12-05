import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../config/constants.dart';
import '../../../../di/providers.dart';
import '../../../../di/session.dart';
import '../../../../domain/models/hasta_ciktisi.dart';
import '../../../../utils/turkce.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/patient_home_view_model.dart';

const _govde = TextStyle(fontSize: MyosaTextSize.hastaGovde);
const _altyazi = TextStyle(
  fontSize: MyosaTextSize.hastaAltyazi,
  fontWeight: FontWeight.w600,
  height: 1.3,
);

/// Hasta ekranının değişen tek bölgesi. Açık acil olay her şeyin önüne geçer.
class PatientContent extends ConsumerWidget {
  const PatientContent({super.key, required this.durum});

  final PatientHomeState durum;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final acil = durum.acilGorunum;
    return acil != null
        ? SingleChildScrollView(
            child: _AcilIcerigi(gorunum: acil, durum: durum),
          )
        : _NormalIcerik(durum: durum);
  }
}

class _NormalIcerik extends ConsumerWidget {
  const _NormalIcerik({required this.durum});

  final PatientHomeState durum;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final ilac = durum.bekleyenIlac;
    final ilacKarti = ilac == null
        ? null
        : _IlacKarti(
            metin: l10n.patientMedDue(ilac.etiket),
            onIctim: () async {
              final ok = await ref
                  .read(patientHomeViewModelProvider.notifier)
                  .ilacIctim();
              if (!ok && context.mounted) hataGoster(context);
            },
          );

    final Widget govde = switch (durum.icerik) {
      Karsilama() => _IkonluMetin(
        ikon: MyosaIcons.iyi,
        metin: l10n.patientGreeting(durum.hasta?.kisaAd ?? ''),
      ),
      Dinleniyor(:final metin) => _IkonluMetin(
        ikon: MyosaIcons.dinliyor,
        baslik: l10n.patientListening,
        metin: metin.isEmpty ? l10n.patientListeningHint : '“$metin”',
      ),
      Dusunuyor(:final soru) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('“$soru”', style: _govde),
          const SizedBox(height: MyosaSpacing.md),
          Row(
            children: [
              const SizedBox.square(
                dimension: MyosaSizes.ikon,
                child: CircularProgressIndicator(),
              ),
              const SizedBox(width: MyosaSpacing.md),
              Text(l10n.patientThinking, style: _altyazi),
            ],
          ),
        ],
      ),
      Cevap(:final metin) => Text(metin, style: _altyazi),
      Duyuru(:final cikti) => _IkonluMetin(
        ikon: switch (cikti.tur) {
          CiktiTuru.refakatciMesaji => MyosaIcons.mesaj,
          CiktiTuru.hatirlatma => MyosaIcons.saat,
          CiktiTuru.sohbetDaveti => MyosaIcons.sohbet,
          CiktiTuru.yolTarifi => MyosaIcons.ev,
          CiktiTuru.sakinlestirme || CiktiTuru.iyiMisin => MyosaIcons.iyi,
        },
        metin: cikti.metin,
      ),
      IlacKaydedildi(:final saat, :final sonuc) => _IkonluMetin(
        ikon: sonuc.zatenAlindi ? MyosaIcons.uyari : MyosaIcons.tamam,
        metin: sonuc.zatenAlindi
            ? l10n.patientMedAlreadyTaken(saat.etiket, Bicim.saat(sonuc.zaman))
            : l10n.patientMedSaved(saat.etiket),
      ),
      HastaHata(:final tur) => _IkonluMetin(
        ikon: MyosaIcons.bilgi,
        metin: switch (tur) {
          HastaHatasi.mikrofonYok => l10n.patientMicError,
          HastaHatasi.aiYok =>
            durum.refakatci == null
                ? l10n.patientAiErrorNoContact
                : l10n.patientAiError(belirtmeHali(durum.refakatci!.kisaAd)),
        },
      ),
    };

    // Bekleyen ilaç varken karşılama metni ikinci planda kalır; tek konu ilaçtır.
    if (ilacKarti != null && durum.icerik is Karsilama) {
      return Center(child: SingleChildScrollView(child: ilacKarti));
    }

    // İlaç kartı içerik alanının altına sabit; uzun cevap üstte kayar, düğme hiç kesilmez.
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(child: SingleChildScrollView(child: govde)),
        if (ilacKarti != null) ...[
          const SizedBox(height: MyosaSpacing.lg),
          ilacKarti,
        ],
      ],
    );
  }
}

class _IkonluMetin extends StatelessWidget {
  const _IkonluMetin({required this.ikon, required this.metin, this.baslik});

  final IconData ikon;
  final String? baslik;
  final String metin;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(ikon, size: MyosaSizes.ikonBuyuk, color: MyosaColors.birincil),
        const SizedBox(height: MyosaSpacing.sm),
        if (baslik != null) Text(baslik!, style: _govde),
        Text(metin, style: _altyazi),
      ],
    );
  }
}

class _IlacKarti extends StatelessWidget {
  const _IlacKarti({required this.metin, required this.onIctim});

  final String metin;
  final VoidCallback onIctim;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Container(
      padding: const EdgeInsets.all(MyosaSpacing.md),
      decoration: BoxDecoration(
        color: MyosaColors.uyariSariZemin,
        borderRadius: BorderRadius.circular(MyosaRadius.md),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(MyosaIcons.ilac, size: MyosaSizes.ikon),
              const SizedBox(width: MyosaSpacing.sm),
              Expanded(child: Text(metin, style: _govde)),
            ],
          ),
          const SizedBox(height: MyosaSpacing.md),
          SizedBox(
            height: MyosaSizes.hastaButonYukseklik,
            child: FilledButton.icon(
              onPressed: onIctim,
              icon: const Icon(MyosaIcons.tamam),
              label: Text(
                l10n.patientMedTaken,
                style: const TextStyle(fontSize: MyosaTextSize.hastaButon),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Acil zincirinin hastaya görünen yüzü (§7.2).
class _AcilIcerigi extends ConsumerWidget {
  const _AcilIcerigi({required this.gorunum, required this.durum});

  final AcilGorunum gorunum;
  final PatientHomeState durum;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final vm = ref.read(patientHomeViewModelProvider.notifier);

    Future<void> calistir(Future<bool> Function() islem) async {
      if (!await islem() && context.mounted) hataGoster(context);
    }

    return switch (gorunum) {
      AcilGorunum.iyiMisin => _Soru(
        soru: l10n.patientAreYouOk,
        evet: l10n.patientImOk,
        evetIkon: MyosaIcons.iyi,
        hayir: l10n.patientNeedHelp,
        hayirIkon: MyosaIcons.yardim,
        onEvet: () => calistir(() => vm.iyiMisinCevapla(iyi: true)),
        onHayir: () => calistir(() => vm.iyiMisinCevapla(iyi: false)),
      ),
      AcilGorunum.yardimGeliyor => _IkonluMetin(
        ikon: MyosaIcons.yardim,
        baslik: l10n.patientEmergencyStarted,
        metin: l10n.patientHelpComing(
          durum.refakatci?.kisaAd ?? l10n.patientFamily,
        ),
      ),
      AcilGorunum.yardimSorusu => _Soru(
        soru: l10n.patientHelpQuestion,
        evet: l10n.patientYesCall,
        evetIkon: MyosaIcons.ara,
        hayir: l10n.patientNo,
        hayirIkon: MyosaIcons.iyi,
        onEvet: () => calistir(vm.acilYardimAra),
        onHayir: () => calistir(() => vm.iyiMisinCevapla(iyi: true)),
      ),
      AcilGorunum.aramaEkrani => const _AramaEkrani(),
    };
  }
}

class _Soru extends StatelessWidget {
  const _Soru({
    required this.soru,
    required this.evet,
    required this.evetIkon,
    required this.hayir,
    required this.hayirIkon,
    required this.onEvet,
    required this.onHayir,
  });

  final String soru;
  final String evet;
  final IconData evetIkon;
  final String hayir;
  final IconData hayirIkon;
  final VoidCallback onEvet;
  final VoidCallback onHayir;

  @override
  Widget build(BuildContext context) {
    const yazi = TextStyle(fontSize: MyosaTextSize.hastaButon);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(soru, style: _altyazi),
        const SizedBox(height: MyosaSpacing.lg),
        SizedBox(
          height: MyosaSizes.hastaButonYukseklik,
          child: FilledButton.icon(
            onPressed: onEvet,
            icon: Icon(evetIkon),
            label: Text(evet, style: yazi),
          ),
        ),
        const SizedBox(height: MyosaSpacing.md),
        SizedBox(
          height: MyosaSizes.hastaButonYukseklik,
          child: OutlinedButton.icon(
            onPressed: onHayir,
            icon: Icon(hayirIkon),
            label: Text(hayir, style: yazi),
          ),
        ),
      ],
    );
  }
}

/// Telefonu açan kişiye okunacak kimlik ve adres; numara tuşlanmış açılır.
class _AramaEkrani extends ConsumerWidget {
  const _AramaEkrani();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final hasta = ref.watch(aktifHastaProvider).value;
    final ulke = ref.watch(profilProvider).value?.ulke ?? 'TR';
    final numara = acilNumara(ulke);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(l10n.patientEmergencyIntro, style: _govde),
        const SizedBox(height: MyosaSpacing.sm),
        Text(
          l10n.patientEmergencyScript(
            hasta?.gercekAd ?? '',
            hasta?.adresMetni ?? l10n.patientEmergencyNoAddress,
          ),
          style: const TextStyle(
            fontSize: MyosaTextSize.acilAdres,
            fontWeight: FontWeight.w700,
            height: 1.3,
          ),
        ),
        const SizedBox(height: MyosaSpacing.lg),
        SizedBox(
          height: MyosaSizes.hastaButonYukseklik,
          child: FilledButton.icon(
            style: FilledButton.styleFrom(
              backgroundColor: MyosaColors.uyariKirmizi,
              foregroundColor: MyosaColors.uyariUzeri,
            ),
            onPressed: () => ref.read(phoneServiceProvider).ara(numara),
            icon: const Icon(MyosaIcons.ara),
            label: Text(
              l10n.patientCallEmergency(numara),
              style: const TextStyle(fontSize: MyosaTextSize.hastaButon),
            ),
          ),
        ),
      ],
    );
  }
}
