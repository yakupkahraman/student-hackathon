import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../di/providers.dart';
import '../../../../di/session.dart';
import '../../../../routing/routes.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/caregiver_view_models.dart';
import 'add_patient_screen.dart';
import 'alerts_screen.dart';
import 'chat_screen.dart';
import 'map_screen.dart';
import 'status_screen.dart';

/// Refakatçi uygulamasının alt sekmeleri. Sekmeler arasında durum korunsun diye IndexedStack.
class CaregiverShell extends ConsumerStatefulWidget {
  const CaregiverShell({super.key});

  @override
  ConsumerState<CaregiverShell> createState() => _CaregiverShellState();
}

class _CaregiverShellState extends ConsumerState<CaregiverShell> {
  var _sekme = 0;

  @override
  Widget build(BuildContext context) {
    ref.watch(alertWatcherProvider);
    final l10n = AppLocalizations.of(context);
    final hastaAdi = ref.watch(aktifHastaProvider).value?.kisaAd ?? '';
    final acikUyari = (ref.watch(bildirimlerProvider).value ?? const [])
        .where((b) => b.acik)
        .length;
    final hastaId = ref.watch(aktifHastaIdProvider);
    if (hastaId case AsyncData(value: null)) return const AddPatientScreen();

    final basliklar = [
      l10n.caregiverHomeTitle(hastaAdi),
      l10n.tabAlerts,
      l10n.tabMap,
      l10n.tabAsk,
      l10n.tabMore,
    ];

    return Scaffold(
      appBar: AppBar(title: Text(basliklar[_sekme])),
      body: hastaId.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) =>
            EmptyState(icon: MyosaIcons.uyari, message: l10n.genericError),
        data: (_) => IndexedStack(
          index: _sekme,
          children: [
            StatusScreen(
              onUyarilaraGit: () => setState(() => _sekme = 1),
              onHaritayaGit: () => setState(() => _sekme = 2),
              onSor: (soru) {
                setState(() => _sekme = 3);
                if (soru != null) {
                  ref.read(chatViewModelProvider.notifier).gonder(soru);
                }
              },
            ),
            const AlertsScreen(),
            const MapScreen(),
            const ChatScreen(),
            const _DahaFazla(),
          ],
        ),
      ),
      // Zeminle aynı renk; içerikten yalnızca ince bir çizgiyle ayrılır.
      bottomNavigationBar: DecoratedBox(
        decoration: const BoxDecoration(
          border: Border(
            top: BorderSide(
              color: MyosaColors.kenarlik,
              width: MyosaSizes.cizgiInce,
            ),
          ),
        ),
        child: NavigationBar(
          selectedIndex: _sekme,
          onDestinationSelected: (i) => setState(() => _sekme = i),
          destinations: [
            for (final (ikon, etiket, rozet) in [
              (MyosaIcons.durum, l10n.tabStatus, 0),
              (MyosaIcons.uyarilar, l10n.tabAlerts, acikUyari),
              (MyosaIcons.harita, l10n.tabMap, 0),
              (MyosaIcons.sohbet, l10n.tabAsk, 0),
              (MyosaIcons.dahaFazla, l10n.tabMore, 0),
            ])
              NavigationDestination(
                icon: _Rozetli(sayi: rozet, child: MyosaIkon(ikon)),
                selectedIcon: _Rozetli(
                  sayi: rozet,
                  child: MyosaIkon(ikon, dolu: true),
                ),
                label: etiket,
              ),
          ],
        ),
      ),
    );
  }
}

class _Rozetli extends StatelessWidget {
  const _Rozetli({required this.sayi, required this.child});

  final int sayi;
  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Badge(isLabelVisible: sayi > 0, label: Text('$sayi'), child: child);
}

class _DahaFazla extends ConsumerWidget {
  const _DahaFazla();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final ogeler = [
      (MyosaIcons.zamanCizelgesi, l10n.moreTimeline, Routes.zaman),
      (MyosaIcons.takvim, l10n.moreCalendar, Routes.takvim),
      (MyosaIcons.ilac, l10n.moreMedication, Routes.ilac),
      (MyosaIcons.not, l10n.moreNotes, Routes.notlar),
      (MyosaIcons.mesaj, l10n.moreMessages, Routes.mesajlar),
      (MyosaIcons.rapor, l10n.moreReports, Routes.raporlar),
      (MyosaIcons.demo, l10n.moreDemo, Routes.demo),
    ];
    return ListView(
      children: [
        for (final (ikon, ad, yol) in ogeler)
          ListTile(
            leading: MyosaIkon(ikon),
            title: Text(ad),
            trailing: const MyosaIkon(MyosaIcons.ileri),
            onTap: () => context.push(yol),
          ),
        const Divider(),
        ListTile(
          leading: const MyosaIkon(MyosaIcons.cikis),
          title: Text(l10n.signOut),
          onTap: () => ref.read(authRepositoryProvider).cikisYap(),
        ),
      ],
    );
  }
}
