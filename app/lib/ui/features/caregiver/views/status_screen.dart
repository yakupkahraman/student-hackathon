import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../domain/models/bildirim.dart';
import '../../../../domain/models/ilac.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../../../core/widgets/myosa_logo.dart';
import '../view_models/caregiver_view_models.dart';
import 'chat_screen.dart';

class StatusScreen extends ConsumerWidget {
  const StatusScreen({
    super.key,
    required this.onUyarilaraGit,
    required this.onHaritayaGit,
    required this.onSor,
  });

  final VoidCallback onUyarilaraGit;
  final VoidCallback onHaritayaGit;

  /// Sor sekmesine geçer; soru verilmişse onu da gönderir.
  final void Function(String? soru) onSor;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return AsyncView(
      value: ref.watch(statusViewModelProvider),
      builder: (d) {
        final konum = d.sonKonum;
        final pilDusuk = (d.cihaz?.pil ?? 100) < 20;
        final alinan = d.ilaclar.where((i) => i.alindi).length;
        return ListView(
          padding: const EdgeInsets.all(MyosaSpacing.md),
          children: [
            _UyariKarti(
              acilSuruyor: d.acilSuruyor,
              uyarilar: d.acikUyarilar,
              onTap: onUyarilaraGit,
            ),
            const SizedBox(height: MyosaSpacing.sm),
            _SorKarti(hastaAdi: d.hasta.kisaAd, onSor: onSor),
            const SizedBox(height: MyosaSpacing.sm),
            // Konum büyük kart; sinyal ve pil yanında üst üste. Yükseklikler birbirini izler.
            IntrinsicHeight(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Expanded(
                    child: _Kutu(
                      zemin: MyosaColors.kartMavi,
                      ikon: MyosaIcons.konum,
                      baslik: l10n.statusLocation,
                      deger: konum == null
                          ? l10n.statusUnknown
                          : konum.bolgeIci == true
                          ? konum.bilinenYer ?? l10n.statusInZone
                          : l10n.statusOutOfZone,
                      alt: konum == null
                          ? null
                          : gecenSure(l10n, d.simdi, konum.zaman),
                      uyari: konum?.bolgeIci == false,
                      onTap: onHaritayaGit,
                    ),
                  ),
                  const SizedBox(width: MyosaSpacing.sm),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Expanded(
                          child: _Kutu(
                            zemin: MyosaColors.kartSari,
                            ikon: MyosaIcons.sinyal,
                            baslik: l10n.statusLastSignal,
                            deger: d.cihaz?.sonSinyal == null
                                ? l10n.statusUnknown
                                : gecenSure(l10n, d.simdi, d.cihaz!.sonSinyal!),
                          ),
                        ),
                        const SizedBox(height: MyosaSpacing.sm),
                        Expanded(
                          child: _Kutu(
                            zemin: MyosaColors.kartKum,
                            ikon: MyosaIcons.pil,
                            baslik: l10n.statusBattery,
                            deger: d.cihaz?.pil == null
                                ? l10n.statusUnknown
                                : '%${d.cihaz!.pil}',
                            uyari: pilDusuk,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: MyosaSpacing.sm),
            _KartZemini(
              zemin: MyosaColors.kartYesil,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      const _IkonDairesi(ikon: MyosaIcons.ilac),
                      const SizedBox(width: MyosaSpacing.sm),
                      Expanded(
                        child: Text(
                          l10n.statusMedsToday,
                          style: Theme.of(context).textTheme.titleMedium
                              ?.copyWith(fontWeight: FontWeight.w600),
                        ),
                      ),
                      if (d.ilaclar.isNotEmpty)
                        Text(
                          '$alinan / ${d.ilaclar.length}',
                          style: _degerStili(context),
                        ),
                    ],
                  ),
                  const SizedBox(height: MyosaSpacing.sm),
                  if (d.ilaclar.isEmpty) Text(l10n.medEmpty),
                  for (final ilac in d.ilaclar) IlacSatiri(durum: ilac),
                ],
              ),
            ),
          ],
        );
      },
    );
  }
}

TextStyle? _degerStili(BuildContext context) => Theme.of(context)
    .textTheme
    .headlineSmall
    ?.copyWith(
      fontSize: MyosaTextSize.kartDeger,
      fontWeight: FontWeight.w600,
      height: 1.15,
    );

/// Renkli, yuvarlak köşeli kart. Material olduğu için içindeki dokunma efektleri görünür.
class _KartZemini extends StatelessWidget {
  const _KartZemini({
    required this.zemin,
    required this.child,
    this.onTap,
    this.yazi = MyosaColors.murekkep,
  });

  final Color zemin;
  final Color yazi;
  final Widget child;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: zemin,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.kart)),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(MyosaSpacing.md),
          // Koyu zeminli kartta içerideki metin ve ikonlar kendiliğinden açık renge döner.
          child: IconTheme.merge(
            data: IconThemeData(color: yazi),
            child: DefaultTextStyle.merge(
              style: TextStyle(color: yazi),
              child: child,
            ),
          ),
        ),
      ),
    );
  }
}

class _IkonDairesi extends StatelessWidget {
  const _IkonDairesi({required this.ikon, this.renk = MyosaColors.murekkep});

  final MyosaIkonVerisi ikon;
  final Color renk;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(MyosaSpacing.sm),
      decoration: const BoxDecoration(
        color: MyosaColors.yuzey,
        shape: BoxShape.circle,
      ),
      child: MyosaIkon(ikon, size: MyosaSizes.ikon, color: renk),
    );
  }
}

/// Tek bir ölçümün kartı: ikon, ne olduğu, değeri. Dokunulabiliyorsa köşede ok durur.
class _Kutu extends StatelessWidget {
  const _Kutu({
    required this.zemin,
    required this.ikon,
    required this.baslik,
    required this.deger,
    this.alt,
    this.uyari = false,
    this.onTap,
  });

  final Color zemin;
  final MyosaIkonVerisi ikon;
  final String baslik;
  final String deger;
  final String? alt;
  final bool uyari;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final metin = Theme.of(context).textTheme;
    return _KartZemini(
      zemin: zemin,
      onTap: onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              _IkonDairesi(
                ikon: uyari ? MyosaIcons.uyari : ikon,
                renk: uyari ? MyosaColors.uyariTuruncu : MyosaColors.murekkep,
              ),
              const Spacer(),
              if (onTap != null)
                const MyosaIkon(MyosaIcons.devam, size: MyosaSizes.ikon),
            ],
          ),
          const Spacer(),
          const SizedBox(height: MyosaSpacing.md),
          Text(
            baslik,
            style: metin.bodyMedium?.copyWith(color: MyosaColors.ikincil),
          ),
          const SizedBox(height: MyosaSpacing.xs),
          Text(deger, style: _degerStili(context)),
          if (alt != null)
            Text(
              alt!,
              style: metin.bodyMedium?.copyWith(color: MyosaColors.ikincil),
            ),
        ],
      ),
    );
  }
}

String gecenSure(AppLocalizations l10n, DateTime simdi, DateTime zaman) {
  final dk = simdi.difference(zaman).inMinutes;
  if (dk < 1) return l10n.justNow;
  if (dk < 60) return l10n.minutesAgo(dk);
  if (dk < 60 * 24) return l10n.hoursAgo(dk ~/ 60);
  return Bicim.gunVeSaat(zaman);
}

/// Sor'un ana sayfadaki girişi: kartın kendisi Sor sekmesini açar, öneriler soruyu da gönderir.
class _SorKarti extends StatelessWidget {
  const _SorKarti({required this.hastaAdi, required this.onSor});

  final String hastaAdi;
  final void Function(String? soru) onSor;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return _KartZemini(
      zemin: MyosaColors.kartSari,
      onTap: () => onSor(null),
      // Filigran kartın dışına taşar; kartın köşesi keser.
      child: Stack(
        clipBehavior: Clip.none,
        children: [
          const Positioned(
            right: -MyosaSpacing.xxl,
            bottom: -MyosaSpacing.xxl,
            child: ExcludeSemantics(
              child: Opacity(
                opacity: MyosaSizes.filigranOpaklik,
                child: MyosaIsaret(boyut: MyosaSizes.filigran),
              ),
            ),
          ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const _IkonDairesi(ikon: MyosaIcons.ai),
                  const SizedBox(width: MyosaSpacing.md),
                  Expanded(
                    child: Text(l10n.askTitle, style: _degerStili(context)),
                  ),
                  const MyosaIkon(MyosaIcons.devam),
                ],
              ),
              const SizedBox(height: MyosaSpacing.sm),
              Text(
                l10n.chatEmpty(hastaAdi),
                style: Theme.of(context).textTheme.bodyMedium
                    ?.copyWith(color: MyosaColors.ikincil),
              ),
              const SizedBox(height: MyosaSpacing.md),
              SoruOnerileri(tekSatir: true, onSor: (soru) async => onSor(soru)),
            ],
          ),
        ],
      ),
    );
  }
}

/// Açık uyarıların tek kartı: acil sürüyorsa kırmızı, uyarı varsa marka mavisi, yoksa sakin yeşil.
/// Ayrıntılar Uyarılar sekmesinde; burada yalnızca kaç tane olduğu ve en yenisi.
class _UyariKarti extends StatelessWidget {
  const _UyariKarti({
    required this.acilSuruyor,
    required this.uyarilar,
    required this.onTap,
  });

  final bool acilSuruyor;
  final List<Bildirim> uyarilar;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final metin = Theme.of(context).textTheme;
    final sakin = !acilSuruyor && uyarilar.isEmpty;
    final (zemin, yazi, ikon) = acilSuruyor
        ? (MyosaColors.uyariKirmizi, MyosaColors.uyariUzeri, MyosaIcons.acil)
        : sakin
        ? (MyosaColors.kartYesil, MyosaColors.murekkep, MyosaIcons.tamam)
        : (
            MyosaColors.birincil,
            MyosaColors.birincilUzeri,
            MyosaIcons.uyarilar,
          );
    final enYeni = uyarilar.firstOrNull;

    return _KartZemini(
      zemin: zemin,
      yazi: yazi,
      onTap: sakin ? null : onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              _IkonDairesi(
                ikon: ikon,
                renk: acilSuruyor
                    ? MyosaColors.uyariKirmizi
                    : sakin
                    ? MyosaColors.murekkep
                    : MyosaColors.birincil,
              ),
              const SizedBox(width: MyosaSpacing.md),
              Expanded(
                child: Text(
                  acilSuruyor
                      ? l10n.statusEmergencyActive
                      : sakin
                      ? l10n.statusNoOpenAlerts
                      : l10n.statusOpenAlerts(uyarilar.length),
                  style: _degerStili(context)?.copyWith(color: yazi),
                ),
              ),
              if (!sakin) const MyosaIkon(MyosaIcons.devam),
            ],
          ),
          if (enYeni != null) ...[
            const SizedBox(height: MyosaSpacing.md),
            Row(
              children: [
                SeviyeCipi(seviye: enYeni.seviye),
                const SizedBox(width: MyosaSpacing.sm),
                Expanded(
                  child: Text(
                    enYeni.baslik,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: metin.bodyMedium?.copyWith(color: yazi),
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}

/// İlaç saati + durum + "Verdim". Durum ekranı ve ilaç ekranı paylaşır.
class IlacSatiri extends ConsumerWidget {
  const IlacSatiri({super.key, required this.durum});

  final IlacGunDurumu durum;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final kayit = durum.kayit;
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: MyosaIkon(
        durum.alindi ? MyosaIcons.tamam : MyosaIcons.ilac,
        color: durum.alindi ? MyosaColors.basariMetin : MyosaColors.murekkep,
      ),
      title: Text('${durum.saat.saat.metin} · ${durum.saat.etiket}'),
      subtitle: Text(
        kayit == null
            ? l10n.medNotTaken
            : l10n.medTakenAt(
                Bicim.saat(kayit.alindiZamani),
                switch (kayit.kaynak) {
                  IlacKaynagi.refakatci => l10n.medSourceCaregiver,
                  IlacKaynagi.hastaButon => l10n.medSourceButton,
                  IlacKaynagi.hastaBeyan => l10n.medSourceVoice,
                },
              ),
      ),
      trailing: durum.alindi
          ? null
          : OutlinedButton(
              onPressed: () async {
                final sonuc = await ref
                    .read(careViewModelProvider.notifier)
                    .ilacVerdim(durum.saat.id);
                if (!context.mounted) return;
                if (sonuc == null) {
                  hataGoster(context);
                } else if (sonuc.zatenAlindi) {
                  bilgiGoster(context, l10n.medAlreadyTaken);
                }
              },
              child: Text(l10n.medGive),
            ),
    );
  }
}
