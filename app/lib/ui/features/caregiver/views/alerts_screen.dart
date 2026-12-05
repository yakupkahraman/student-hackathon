import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../di/session.dart';
import '../../../../domain/models/bildirim.dart';
import '../../../../routing/routes.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/caregiver_view_models.dart';

class AlertsScreen extends ConsumerWidget {
  const AlertsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return AsyncView(
      value: ref.watch(bildirimlerProvider),
      builder: (liste) => liste.isEmpty
          ? EmptyState(icon: MyosaIcons.uyarilar, message: l10n.alertsEmpty)
          : ListView.separated(
              padding: const EdgeInsets.all(MyosaSpacing.md),
              itemCount: liste.length,
              separatorBuilder: (_, _) =>
                  const SizedBox(height: MyosaSpacing.sm),
              itemBuilder: (context, i) => _UyariKarti(bildirim: liste[i]),
            ),
    );
  }
}

class _UyariKarti extends StatelessWidget {
  const _UyariKarti({required this.bildirim});

  final Bildirim bildirim;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(MyosaRadius.md),
        onTap: () => context.push(Routes.uyari(bildirim.id)),
        child: Padding(
          padding: const EdgeInsets.all(MyosaSpacing.md),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  SeviyeCipi(seviye: bildirim.seviye),
                  const SizedBox(width: MyosaSpacing.sm),
                  Expanded(
                    child: Text(
                      Bicim.gunVeSaat(bildirim.olusturuldu),
                      style: const TextStyle(color: MyosaColors.ikincil),
                    ),
                  ),
                  Text(
                    durumMetni(l10n, bildirim.durum),
                    style: const TextStyle(
                      color: MyosaColors.ikincil,
                      fontSize: MyosaTextSize.kucuk,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: MyosaSpacing.sm),
              Text(
                bildirim.baslik,
                style: Theme.of(context).textTheme.titleMedium
                    ?.copyWith(fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: MyosaSpacing.xs),
              Text(
                bildirim.metin,
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

String durumMetni(AppLocalizations l10n, UyariDurumu durum) => switch (durum) {
  UyariDurumu.yeni || UyariDurumu.iletildi => l10n.alertStatusNew,
  UyariDurumu.goruldu => l10n.alertStatusSeen,
  UyariDurumu.ustlenildi => l10n.alertStatusTaken,
  UyariDurumu.cozuldu => l10n.alertStatusResolved,
};

class AlertDetailScreen extends ConsumerStatefulWidget {
  const AlertDetailScreen({super.key, required this.id});

  final String id;

  @override
  ConsumerState<AlertDetailScreen> createState() => _AlertDetailScreenState();
}

class _AlertDetailScreenState extends ConsumerState<AlertDetailScreen> {
  final _not = TextEditingController();

  @override
  void initState() {
    super.initState();
    // Açılış görüldü sayılır; hata önemli değil, tekrar denenir.
    ref.read(alertsViewModelProvider.notifier).goruldu(widget.id);
  }

  @override
  void dispose() {
    _not.dispose();
    super.dispose();
  }

  Future<void> _calistir(Future<bool> islem, String basariMesaji) async {
    final ok = await islem;
    if (!mounted) return;
    ok ? bilgiGoster(context, basariMesaji) : hataGoster(context);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final b = ref.watch(bildirimProvider(widget.id));
    final vm = ref.read(alertsViewModelProvider.notifier);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.alertDetailTitle)),
      body: b == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(MyosaSpacing.md),
              children: [
                Row(
                  children: [
                    SeviyeCipi(seviye: b.seviye),
                    const SizedBox(width: MyosaSpacing.sm),
                    Icon(
                      b.kaynak == UyariKaynagi.kural
                          ? MyosaIcons.kural
                          : MyosaIcons.ai,
                      size: MyosaSizes.ikonKucuk,
                      color: MyosaColors.ikincil,
                    ),
                    const SizedBox(width: MyosaSpacing.xs),
                    Text(
                      b.kaynak == UyariKaynagi.kural
                          ? l10n.alertSourceRule
                          : l10n.alertSourceAi,
                      style: const TextStyle(color: MyosaColors.ikincil),
                    ),
                    const Spacer(),
                    Text(durumMetni(l10n, b.durum)),
                  ],
                ),
                const SizedBox(height: MyosaSpacing.md),
                Text(
                  b.baslik,
                  style: Theme.of(context).textTheme.headlineSmall,
                ),
                const SizedBox(height: MyosaSpacing.xs),
                Text(
                  Bicim.gunVeSaat(b.olusturuldu),
                  style: const TextStyle(color: MyosaColors.ikincil),
                ),
                const SizedBox(height: MyosaSpacing.md),
                Text(b.metin, style: Theme.of(context).textTheme.bodyLarge),
                if (b.kanit.isNotEmpty) ...[
                  SectionTitle(l10n.alertEvidence),
                  for (final e in b.kanit.entries)
                    Text(
                      '${e.key}: ${e.value}',
                      style: const TextStyle(color: MyosaColors.ikincil),
                    ),
                ],
                const SizedBox(height: MyosaSpacing.lg),
                if (b.acik)
                  FilledButton.icon(
                    onPressed: () =>
                        _calistir(vm.ustlen(b.id), l10n.alertTakenOverInfo),
                    icon: const Icon(MyosaIcons.ustlen),
                    label: Text(l10n.alertTakeOver),
                  ),
                SectionTitle(l10n.alertFeedbackTitle),
                if (b.geriBildirim != null)
                  Text(
                    b.geriBildirim == GeriBildirim.dogruUyari
                        ? l10n.alertCorrect
                        : l10n.alertNormal,
                  ),
                TextField(
                  controller: _not,
                  decoration: InputDecoration(hintText: l10n.alertNoteHint),
                ),
                const SizedBox(height: MyosaSpacing.sm),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => _calistir(
                          vm.geriBildirim(
                            b.id,
                            GeriBildirim.dogruUyari,
                            not: _not.text.trim().isEmpty ? null : _not.text,
                          ),
                          l10n.alertFeedbackSaved,
                        ),
                        icon: const Icon(MyosaIcons.dogru),
                        label: Text(l10n.alertCorrect),
                      ),
                    ),
                    const SizedBox(width: MyosaSpacing.sm),
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => _calistir(
                          vm.geriBildirim(
                            b.id,
                            GeriBildirim.normal,
                            not: _not.text.trim().isEmpty ? null : _not.text,
                          ),
                          l10n.alertFeedbackSaved,
                        ),
                        icon: const Icon(MyosaIcons.normal),
                        label: Text(l10n.alertNormal),
                      ),
                    ),
                  ],
                ),
              ],
            ),
    );
  }
}
