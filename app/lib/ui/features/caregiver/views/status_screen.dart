import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../domain/models/bildirim.dart';
import '../../../../domain/models/ilac.dart';
import '../../../../routing/routes.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/caregiver_view_models.dart';

class StatusScreen extends ConsumerWidget {
  const StatusScreen({super.key, required this.onUyarilaraGit});

  final VoidCallback onUyarilaraGit;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return AsyncView(
      value: ref.watch(statusViewModelProvider),
      builder: (d) {
        final konum = d.sonKonum;
        return ListView(
          padding: const EdgeInsets.all(MyosaSpacing.md),
          children: [
            if (d.acilSuruyor)
              _Bant(
                seviye: UyariSeviyesi.kirmizi,
                metin: l10n.statusEmergencyActive,
                onTap: onUyarilaraGit,
              ),
            for (final b in d.acikUyarilar.take(3))
              _Bant(
                seviye: b.seviye,
                metin: b.baslik,
                onTap: () => context.push(Routes.uyari(b.id)),
              ),
            if (d.acikUyarilar.isEmpty && !d.acilSuruyor)
              _Satir(ikon: MyosaIcons.tamam, baslik: l10n.statusNoOpenAlerts),
            const SizedBox(height: MyosaSpacing.md),
            _Satir(
              ikon: MyosaIcons.konum,
              baslik: l10n.statusLocation,
              deger: konum == null
                  ? l10n.statusUnknown
                  : [
                      if (konum.bolgeIci == true)
                        konum.bilinenYer ?? l10n.statusInZone
                      else
                        l10n.statusOutOfZone,
                      gecenSure(l10n, d.simdi, konum.zaman),
                    ].join(' · '),
              uyari: konum?.bolgeIci == false,
            ),
            _Satir(
              ikon: MyosaIcons.sinyal,
              baslik: l10n.statusLastSignal,
              deger: d.cihaz?.sonSinyal == null
                  ? l10n.statusUnknown
                  : gecenSure(l10n, d.simdi, d.cihaz!.sonSinyal!),
            ),
            _Satir(
              ikon: MyosaIcons.pil,
              baslik: l10n.statusBattery,
              deger: d.cihaz?.pil == null
                  ? l10n.statusUnknown
                  : '%${d.cihaz!.pil}',
              uyari: (d.cihaz?.pil ?? 100) < 20,
            ),
            SectionTitle(l10n.statusMedsToday),
            if (d.ilaclar.isEmpty) Text(l10n.medEmpty),
            for (final ilac in d.ilaclar) IlacSatiri(durum: ilac),
          ],
        );
      },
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

class _Bant extends StatelessWidget {
  const _Bant({required this.seviye, required this.metin, this.onTap});

  final UyariSeviyesi seviye;
  final String metin;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: MyosaSpacing.sm),
      child: Card(
        child: ListTile(
          onTap: onTap,
          leading: SeviyeCipi(seviye: seviye),
          title: Text(metin),
          trailing: const Icon(MyosaIcons.ileri),
        ),
      ),
    );
  }
}

class _Satir extends StatelessWidget {
  const _Satir({
    required this.ikon,
    required this.baslik,
    this.deger,
    this.uyari = false,
  });

  final IconData ikon;
  final String baslik;
  final String? deger;
  final bool uyari;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: Icon(
        uyari ? MyosaIcons.uyari : ikon,
        color: uyari ? MyosaColors.uyariTuruncu : MyosaColors.murekkep,
      ),
      title: Text(baslik),
      subtitle: deger == null ? null : Text(deger!),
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
      leading: Icon(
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
