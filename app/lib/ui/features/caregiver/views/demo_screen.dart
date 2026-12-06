import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../data/repositories/demo_repository.dart';
import '../../../../di/session.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/demo_view_model.dart';

/// Sahnede kural motorunu tetiklemek için; gerçek kullanımda görünmez (§11.2).
class DemoScreen extends ConsumerWidget {
  const DemoScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final calisiyor = ref.watch(demoViewModelProvider);
    final vm = ref.read(demoViewModelProvider.notifier);
    final simdi = ref.watch(simdiProvider).value;
    final fark = ref.watch(aktifHastaProvider).value?.demoSaatFarki;

    Future<void> calistir(Future<bool> islem) async {
      final ok = await islem;
      if (!context.mounted) return;
      ok ? bilgiGoster(context, l10n.demoDone) : hataGoster(context);
    }

    Widget dugme(
      String etiket,
      MyosaIkonVerisi ikon,
      Future<bool> Function() islem,
    ) => OutlinedButton.icon(
      onPressed: calisiyor ? null : () => calistir(islem()),
      icon: MyosaIkon(ikon),
      label: Text(etiket),
    );

    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreDemo)),
      body: ListView(
        padding: const EdgeInsets.all(MyosaSpacing.md),
        children: [
          if (calisiyor) const LinearProgressIndicator(),
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const MyosaIkon(MyosaIcons.saat),
            title: Text(
              simdi == null ? '' : l10n.demoClock(Bicim.gunVeSaat(simdi)),
            ),
            subtitle: fark == null || fark == Duration.zero
                ? null
                : Text(l10n.demoOffset(fark.inMinutes)),
          ),
          SectionTitle(l10n.demoLocation),
          Wrap(
            spacing: MyosaSpacing.sm,
            runSpacing: MyosaSpacing.sm,
            children: [
              dugme(
                l10n.demoHome,
                MyosaIcons.ev,
                () => vm.konumaTasi(DemoKonumu.ev),
              ),
              dugme(
                l10n.demoMarket,
                MyosaIcons.konum,
                () => vm.konumaTasi(DemoKonumu.carsi),
              ),
              dugme(
                l10n.demoNear,
                MyosaIcons.konum,
                () => vm.konumaTasi(DemoKonumu.yakin),
              ),
              dugme(
                l10n.demoFar,
                MyosaIcons.uyari,
                () => vm.konumaTasi(DemoKonumu.uzak),
              ),
            ],
          ),
          SectionTitle(l10n.demoTime),
          Wrap(
            spacing: MyosaSpacing.sm,
            runSpacing: MyosaSpacing.sm,
            children: [
              for (final dk in const [30, 60, 180])
                dugme(
                  l10n.demoForward(dk),
                  MyosaIcons.saat,
                  () => vm.saatIleriAl(Duration(minutes: dk)),
                ),
            ],
          ),
          SectionTitle(l10n.demoScenarios),
          for (final s in DemoSenaryo.values)
            Padding(
              padding: const EdgeInsets.only(bottom: MyosaSpacing.sm),
              child: dugme(
                _senaryoAdi(l10n, s),
                MyosaIcons.demo,
                () => vm.senaryo(s),
              ),
            ),
          const SizedBox(height: MyosaSpacing.lg),
          FilledButton.icon(
            style: FilledButton.styleFrom(
              backgroundColor: MyosaColors.uyariKirmizi,
              foregroundColor: MyosaColors.uyariUzeri,
            ),
            onPressed: calisiyor ? null : () => calistir(vm.sifirla()),
            icon: const MyosaIkon(MyosaIcons.sifirla),
            label: Text(l10n.demoReset),
          ),
        ],
      ),
    );
  }

  static String _senaryoAdi(AppLocalizations l10n, DemoSenaryo s) =>
      switch (s) {
        DemoSenaryo.ilacSaati => l10n.demoScMed,
        DemoSenaryo.heartbeatKesildi => l10n.demoScSilent,
        DemoSenaryo.pilDusuk => l10n.demoScBattery,
        DemoSenaryo.sohbetDaveti => l10n.demoScInvite,
        DemoSenaryo.acilIlerlet => l10n.demoScEmergency,
        DemoSenaryo.aksamRaporu => l10n.demoScReport,
      };
}
