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
  fontFamily: MyosaFonts.baslik,
  fontSize: MyosaTextSize.hastaAltyazi,
  fontWeight: FontWeight.w500,
  height: 1.25,
  letterSpacing: MyosaTextSize.hastaAltyazi * -0.02,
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
            padding: const EdgeInsets.only(top: MyosaSpacing.lg),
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

    // Anlık durum sohbetin son satırıdır. Cevap zaten geçmişte; karşılama ayrı çizilir.
    final Widget? anlik = switch (durum.icerik) {
      Karsilama() || Cevap() => null,
      Dinleniyor(:final metin) => _HastaMesaji(
        metin: metin.isEmpty ? l10n.patientListeningHint : metin,
        soluk: true,
      ),
      Dusunuyor() => Semantics(
        label: l10n.patientThinking,
        child: const YaziyorNoktalari(),
      ),
      Duyuru(:final cikti) => _MyosaMesaji(
        ikon: switch (cikti.tur) {
          CiktiTuru.refakatciMesaji => MyosaIcons.mesaj,
          CiktiTuru.hatirlatma => MyosaIcons.saat,
          CiktiTuru.sohbetDaveti => MyosaIcons.sohbet,
          CiktiTuru.yolTarifi => MyosaIcons.ev,
          CiktiTuru.sakinlestirme || CiktiTuru.iyiMisin => MyosaIcons.iyi,
        },
        metin: cikti.metin,
      ),
      IlacKaydedildi(:final saat, :final sonuc) => _MyosaMesaji(
        ikon: sonuc.zatenAlindi ? MyosaIcons.uyari : MyosaIcons.tamam,
        metin: sonuc.zatenAlindi
            ? l10n.patientMedAlreadyTaken(saat.etiket, Bicim.saat(sonuc.zaman))
            : l10n.patientMedSaved(saat.etiket),
      ),
      HastaHata(:final tur) => _MyosaMesaji(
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

    final mesajlar = [
      for (final b in durum.balonlar)
        b.hastadan
            ? _HastaMesaji(metin: b.metin)
            : _MyosaMesaji(metin: b.metin),
      ?anlik,
    ];

    // Bekleyen ilaç varken karşılama ikinci planda kalır; tek konu ilaçtır.
    if (ilacKarti != null && mesajlar.isEmpty) {
      return Center(child: SingleChildScrollView(child: ilacKarti));
    }

    // Sohbet uygulamalarındaki gibi alttan dolar: ters liste yeni mesajda en alta yapışır.
    final sohbet = mesajlar.isEmpty
        ? _Karsilama(
            durum: durum,
            onSor: ref.read(patientHomeViewModelProvider.notifier).metinGonder,
          )
        : ListView.separated(
            reverse: true,
            padding: const EdgeInsets.symmetric(vertical: MyosaSpacing.lg),
            itemCount: mesajlar.length,
            separatorBuilder: (_, _) => const SizedBox(height: MyosaSpacing.lg),
            itemBuilder: (_, i) => mesajlar[mesajlar.length - 1 - i],
          );

    // İlaç kartı sohbetin altına sabit; uzun sohbet üstte kayar, düğme hiç kesilmez.
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(child: sohbet),
        if (ilacKarti != null) ...[
          const SizedBox(height: MyosaSpacing.md),
          ilacKarti,
        ],
      ],
    );
  }
}

/// Sohbet başlamadan önceki boş alan: günün özeti ve tek dokunuşla sorulacak sorular.
class _Karsilama extends StatelessWidget {
  const _Karsilama({required this.durum, required this.onSor});

  final PatientHomeState durum;
  final Future<void> Function(String soru) onSor;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final metin = Theme.of(context).textTheme;
    final ilaclar = durum.bugunIlaclari;
    final alinan = ilaclar.where((d) => d.alindi).length;
    final plan = durum.siradakiPlan;
    final sorular = [
      l10n.patientAskToday,
      l10n.patientAskMeds,
      l10n.patientAskChat,
    ];

    // Selamlama sohbetin başlayacağı yere, alta yaslanır; kısa ekranda kayar.
    return LayoutBuilder(
      builder: (context, kutu) => SingleChildScrollView(
        child: ConstrainedBox(
          constraints: BoxConstraints(minHeight: kutu.maxHeight),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.end,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const SizedBox(height: MyosaSpacing.lg),
              Text(
                Bicim.gun(durum.simdi),
                style: _govde.copyWith(color: MyosaColors.ikincil),
              ),
              const SizedBox(height: MyosaSpacing.xs),
              Semantics(
                header: true,
                child: Text(
                  l10n.patientGreeting(durum.hasta?.kisaAd ?? ''),
                  style: metin.displayMedium,
                ),
              ),
              const SizedBox(height: MyosaSpacing.lg),
              IntrinsicHeight(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Expanded(
                      child: _OzetKarti(
                        ikon: ilaclar.isNotEmpty && alinan == ilaclar.length
                            ? MyosaIcons.tamam
                            : MyosaIcons.ilac,
                        zemin: MyosaColors.kartYesil,
                        baslik: l10n.patientTodayMeds,
                        deger: ilaclar.isEmpty
                            ? l10n.patientNoMeds
                            : l10n.patientMedsProgress(alinan, ilaclar.length),
                      ),
                    ),
                    const SizedBox(width: MyosaSpacing.md),
                    Expanded(
                      child: _OzetKarti(
                        ikon: MyosaIcons.takvim,
                        zemin: MyosaColors.kartMavi,
                        baslik: l10n.patientNextTitle,
                        deger: plan == null
                            ? l10n.patientNoPlanShort
                            : Bicim.saat(plan.baslangic),
                        alt: plan?.baslik,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: MyosaSpacing.lg),
              Text(
                l10n.patientGreetingHint,
                style: _govde.copyWith(color: MyosaColors.ikincil, height: 1.4),
              ),
              const SizedBox(height: MyosaSpacing.md),
              Wrap(
                spacing: MyosaSpacing.sm,
                runSpacing: MyosaSpacing.sm,
                children: [
                  for (final soru in sorular)
                    OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        shape: const RoundedRectangleBorder(
                          borderRadius: BorderRadius.all(
                            Radius.circular(MyosaRadius.tam),
                          ),
                        ),
                        side: BorderSide.none,
                        backgroundColor: MyosaColors.kartSari,
                      ),
                      onPressed: () => onSor(soru),
                      child: Text(soru, style: _govde),
                    ),
                ],
              ),
              const SizedBox(height: MyosaSpacing.lg),
            ],
          ),
        ),
      ),
    );
  }
}

/// Karşılamadaki küçük kart: ikon, ne olduğu ve bugünkü değeri.
class _OzetKarti extends StatelessWidget {
  const _OzetKarti({
    required this.ikon,
    required this.baslik,
    required this.deger,
    required this.zemin,
    this.alt,
  });

  final Color zemin;
  final MyosaIkonVerisi ikon;
  final String baslik;
  final String deger;
  final String? alt;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(MyosaSpacing.md),
      decoration: BoxDecoration(
        color: zemin,
        borderRadius: BorderRadius.circular(MyosaRadius.kart),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.all(MyosaSpacing.sm),
            decoration: const BoxDecoration(
              color: MyosaColors.yuzey,
              shape: BoxShape.circle,
            ),
            child: MyosaIkon(ikon, size: MyosaSizes.ikon),
          ),
          const SizedBox(height: MyosaSpacing.md),
          Text(baslik, style: _govde.copyWith(color: MyosaColors.ikincil)),
          const SizedBox(height: MyosaSpacing.xs),
          Text(deger, style: _altyazi),
          if (alt != null) Text(alt!, style: _govde),
        ],
      ),
    );
  }
}

/// Hastanın sözü: sağda, marka mavisi balon. Söylenirken soluk; kesinleşmediği belli olsun.
class _HastaMesaji extends StatelessWidget {
  const _HastaMesaji({required this.metin, this.soluk = false});

  final String metin;
  final bool soluk;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: AlignmentDirectional.centerEnd,
      child: FractionallySizedBox(
        widthFactor: MyosaSizes.balonGenislikOrani,
        alignment: AlignmentDirectional.centerEnd,
        child: Align(
          alignment: AlignmentDirectional.centerEnd,
          child: Opacity(
            opacity: soluk ? MyosaSizes.solukOpaklik : 1,
            child: Container(
              padding: const EdgeInsets.symmetric(
                horizontal: MyosaSpacing.md,
                vertical: MyosaSpacing.sm,
              ),
              decoration: BoxDecoration(
                color: MyosaColors.birincil,
                borderRadius: BorderRadius.circular(MyosaRadius.kart),
              ),
              child: Text(
                metin,
                style: _govde.copyWith(
                  color: MyosaColors.birincilUzeri,
                  height: 1.35,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Myosa'nın sözü: baloncuksuz, büyük altyazı. Okunacak asıl metin bu; kutu onu küçültürdü.
class _MyosaMesaji extends StatelessWidget {
  const _MyosaMesaji({required this.metin, this.ikon});

  final String metin;
  final MyosaIkonVerisi? ikon;

  @override
  Widget build(BuildContext context) {
    final yazi = Text(metin, style: _altyazi);
    if (ikon == null) return yazi;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: MyosaSpacing.xs),
          child: MyosaIkon(ikon!, size: MyosaSizes.ikon),
        ),
        const SizedBox(width: MyosaSpacing.sm),
        Expanded(child: yazi),
      ],
    );
  }
}

class _IkonluMetin extends StatelessWidget {
  const _IkonluMetin({required this.ikon, required this.metin, this.baslik});

  final MyosaIkonVerisi ikon;
  final String? baslik;
  final String metin;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MyosaIkon(ikon, size: MyosaSizes.ikonBuyuk),
        const SizedBox(height: MyosaSpacing.md),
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
        borderRadius: BorderRadius.circular(MyosaRadius.kart),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const MyosaIkon(MyosaIcons.ilac, size: MyosaSizes.ikon),
              const SizedBox(width: MyosaSpacing.sm),
              Expanded(child: Text(metin, style: _govde)),
            ],
          ),
          const SizedBox(height: MyosaSpacing.md),
          SizedBox(
            height: MyosaSizes.hastaButonYukseklik,
            child: FilledButton.icon(
              onPressed: onIctim,
              icon: const MyosaIkon(MyosaIcons.tamam),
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
  final MyosaIkonVerisi evetIkon;
  final String hayir;
  final MyosaIkonVerisi hayirIkon;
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
            icon: MyosaIkon(evetIkon),
            label: Text(evet, style: yazi),
          ),
        ),
        const SizedBox(height: MyosaSpacing.md),
        SizedBox(
          height: MyosaSizes.hastaButonYukseklik,
          child: OutlinedButton.icon(
            onPressed: onHayir,
            icon: MyosaIkon(hayirIkon),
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
            icon: const MyosaIkon(MyosaIcons.ara),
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
