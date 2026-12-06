import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../di/session.dart';
import '../../../../domain/models/ilac.dart';
import '../../../../domain/models/kayit.dart';
import '../../../../domain/models/notlar.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/caregiver_view_models.dart';
import 'status_screen.dart';

// Zaman çizelgesi ---------------------------------------------------------------------

class TimelineScreen extends ConsumerWidget {
  const TimelineScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final olaylar = ref.watch(timelineViewModelProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreTimeline)),
      body: olaylar.isEmpty
          ? EmptyState(
              icon: MyosaIcons.zamanCizelgesi,
              message: l10n.timelineEmpty,
            )
          : ListView.builder(
              itemCount: olaylar.length,
              itemBuilder: (context, i) {
                final o = olaylar[i];
                final (ikon, tur) = switch (o.tur) {
                  OlayTuru.uyari => (MyosaIcons.uyarilar, l10n.timelineAlert),
                  OlayTuru.konusma => (MyosaIcons.kayit, l10n.timelineTalk),
                  OlayTuru.konum => (MyosaIcons.konum, l10n.timelineZone),
                  OlayTuru.ilac => (MyosaIcons.ilac, l10n.timelineMed),
                };
                return ListTile(
                  leading: MyosaIkon(ikon),
                  title: Text(
                    o.metin,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: Text('$tur · ${Bicim.gunVeSaat(o.zaman)}'),
                  trailing: o.seviye == null
                      ? null
                      : SeviyeCipi(seviye: o.seviye!),
                );
              },
            ),
    );
  }
}

// Takvim ------------------------------------------------------------------------------

class CalendarScreen extends ConsumerWidget {
  const CalendarScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreCalendar)),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => showModalBottomSheet<void>(
          context: context,
          isScrollControlled: true,
          builder: (_) => const _TakvimFormu(),
        ),
        icon: const MyosaIkon(MyosaIcons.ekle),
        label: Text(l10n.add),
      ),
      body: AsyncView(
        value: ref.watch(takvimProvider),
        builder: (plan) => plan.isEmpty
            ? EmptyState(icon: MyosaIcons.takvim, message: l10n.calendarEmpty)
            : ListView(
                children: [
                  for (final p in plan)
                    ListTile(
                      leading: const MyosaIkon(MyosaIcons.takvim),
                      title: Text(p.baslik),
                      subtitle: Text(
                        [Bicim.gunVeSaat(p.baslangic), ?p.yerAdi].join(' · '),
                      ),
                      trailing: IconButton(
                        tooltip: l10n.delete,
                        icon: const MyosaIkon(MyosaIcons.sil),
                        onPressed: () async {
                          final ok = await ref
                              .read(careViewModelProvider.notifier)
                              .takvimSil(p.id);
                          if (!ok && context.mounted) hataGoster(context);
                        },
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}

class _TakvimFormu extends ConsumerStatefulWidget {
  const _TakvimFormu();

  @override
  ConsumerState<_TakvimFormu> createState() => _TakvimFormuState();
}

class _TakvimFormuState extends ConsumerState<_TakvimFormu> {
  final _baslik = TextEditingController();
  final _yer = TextEditingController();
  late DateTime _gun = ref.read(clockProvider).bugun();
  TimeOfDay _saat = const TimeOfDay(hour: 10, minute: 0);

  @override
  void dispose() {
    _baslik.dispose();
    _yer.dispose();
    super.dispose();
  }

  Future<void> _kaydet() async {
    if (_baslik.text.trim().isEmpty) return;
    final ok = await ref
        .read(careViewModelProvider.notifier)
        .takvimEkle(
          baslik: _baslik.text.trim(),
          baslangic: DateTime(
            _gun.year,
            _gun.month,
            _gun.day,
            _saat.hour,
            _saat.minute,
          ),
          yerAdi: _yer.text.trim().isEmpty ? null : _yer.text.trim(),
        );
    if (!mounted) return;
    ok ? Navigator.pop(context) : hataGoster(context);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: EdgeInsets.fromLTRB(
        MyosaSpacing.md,
        MyosaSpacing.md,
        MyosaSpacing.md,
        MediaQuery.viewInsetsOf(context).bottom + MyosaSpacing.md,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextField(
            controller: _baslik,
            autofocus: true,
            decoration: InputDecoration(labelText: l10n.calendarTitleField),
          ),
          const SizedBox(height: MyosaSpacing.sm),
          TextField(
            controller: _yer,
            decoration: InputDecoration(labelText: l10n.calendarPlaceField),
          ),
          const SizedBox(height: MyosaSpacing.sm),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  icon: const MyosaIkon(MyosaIcons.takvim),
                  label: Text(Bicim.gun(_gun)),
                  onPressed: () async {
                    final secilen = await showDatePicker(
                      context: context,
                      initialDate: _gun,
                      firstDate: _gun.subtract(const Duration(days: 1)),
                      lastDate: _gun.add(const Duration(days: 365)),
                    );
                    if (secilen != null) setState(() => _gun = secilen);
                  },
                ),
              ),
              const SizedBox(width: MyosaSpacing.sm),
              OutlinedButton.icon(
                icon: const MyosaIkon(MyosaIcons.saat),
                label: Text(_saat.format(context)),
                onPressed: () async {
                  final secilen = await showTimePicker(
                    context: context,
                    initialTime: _saat,
                  );
                  if (secilen != null) setState(() => _saat = secilen);
                },
              ),
            ],
          ),
          const SizedBox(height: MyosaSpacing.md),
          FilledButton(onPressed: _kaydet, child: Text(l10n.save)),
        ],
      ),
    );
  }
}

// İlaç --------------------------------------------------------------------------------

class MedicationScreen extends ConsumerWidget {
  const MedicationScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final saatler = ref.watch(ilacSaatleriProvider).value ?? const [];
    final kayitlar = ref.watch(ilacKayitlariProvider).value ?? const [];
    final bugun = ref.watch(clockProvider).bugun();
    final gunler = [
      for (var i = 0; i < 7; i++) bugun.subtract(Duration(days: i)),
    ];

    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreMedication)),
      body: ListView(
        padding: const EdgeInsets.symmetric(horizontal: MyosaSpacing.md),
        children: [
          Padding(
            padding: const EdgeInsets.only(top: MyosaSpacing.md),
            child: Text(
              l10n.medNoDoseInfo,
              style: const TextStyle(color: MyosaColors.ikincil),
            ),
          ),
          for (final gun in gunler) ...[
            SectionTitle(Bicim.gun(gun)),
            for (final d in ilacGunDurumu(saatler, kayitlar, gun))
              gun == bugun
                  ? IlacSatiri(durum: d)
                  : ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: MyosaIkon(
                        d.alindi ? MyosaIcons.tamam : MyosaIcons.uyari,
                        color: d.alindi
                            ? MyosaColors.basariMetin
                            : MyosaColors.uyariTuruncu,
                      ),
                      title: Text('${d.saat.saat.metin} · ${d.saat.etiket}'),
                      subtitle: Text(
                        d.alindi
                            ? l10n.medTakenShort(
                                Bicim.saat(d.kayit!.alindiZamani),
                              )
                            : l10n.medNotConfirmed,
                      ),
                    ),
          ],
        ],
      ),
    );
  }
}

// Notlar ------------------------------------------------------------------------------

class NotesScreen extends ConsumerWidget {
  const NotesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreNotes)),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(MyosaSpacing.md),
            child: Text(
              l10n.notesExplain,
              style: const TextStyle(color: MyosaColors.ikincil),
            ),
          ),
          Expanded(
            child: AsyncView<List<HastaNotu>>(
              value: ref.watch(notlarProvider),
              builder: (notlar) => notlar.isEmpty
                  ? EmptyState(icon: MyosaIcons.not, message: l10n.notesEmpty)
                  : ListView(
                      children: [
                        for (final n in notlar)
                          ListTile(
                            leading: const MyosaIkon(MyosaIcons.not),
                            title: Text(n.metin),
                            subtitle: Text(Bicim.gunVeSaat(n.zaman)),
                          ),
                      ],
                    ),
            ),
          ),
          _MetinGirisi(
            ipucu: l10n.notesHint,
            onGonder: ref.read(careViewModelProvider.notifier).notEkle,
          ),
        ],
      ),
    );
  }
}

// Mesajlar ----------------------------------------------------------------------------

class MessagesScreen extends ConsumerWidget {
  const MessagesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final hastaAdi = ref.watch(aktifHastaProvider).value?.kisaAd ?? '';
    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreMessages)),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(MyosaSpacing.md),
            child: Text(
              l10n.messagesExplain(hastaAdi),
              style: const TextStyle(color: MyosaColors.ikincil),
            ),
          ),
          Expanded(
            child: AsyncView<List<RefakatciMesaji>>(
              value: ref.watch(mesajlarProvider),
              builder: (mesajlar) => mesajlar.isEmpty
                  ? EmptyState(
                      icon: MyosaIcons.mesaj,
                      message: l10n.messagesEmpty,
                    )
                  : ListView(
                      children: [
                        for (final m in mesajlar)
                          ListTile(
                            leading: MyosaIkon(
                              m.durum == MesajDurumu.iletildi
                                  ? MyosaIcons.tamam
                                  : MyosaIcons.saat,
                            ),
                            title: Text(m.metin),
                            subtitle: Text(
                              m.durum == MesajDurumu.iletildi
                                  ? l10n.messageDelivered(
                                      Bicim.gunVeSaat(
                                        m.iletildigiZaman ?? DateTime.now(),
                                      ),
                                    )
                                  : l10n.messagePending,
                            ),
                          ),
                      ],
                    ),
            ),
          ),
          _MetinGirisi(
            ipucu: l10n.messagesHint,
            onGonder: ref.read(careViewModelProvider.notifier).mesajBirak,
          ),
        ],
      ),
    );
  }
}

class _MetinGirisi extends StatefulWidget {
  const _MetinGirisi({required this.ipucu, required this.onGonder});

  final String ipucu;
  final Future<bool> Function(String metin) onGonder;

  @override
  State<_MetinGirisi> createState() => _MetinGirisiState();
}

class _MetinGirisiState extends State<_MetinGirisi> {
  final _metin = TextEditingController();
  var _gonderiliyor = false;

  @override
  void dispose() {
    _metin.dispose();
    super.dispose();
  }

  Future<void> _gonder() async {
    final metin = _metin.text.trim();
    if (metin.isEmpty || _gonderiliyor) return;
    setState(() => _gonderiliyor = true);
    final ok = await widget.onGonder(metin);
    if (!mounted) return;
    setState(() => _gonderiliyor = false);
    if (ok) {
      _metin.clear();
    } else {
      hataGoster(context);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.all(MyosaSpacing.sm),
        child: Row(
          children: [
            Expanded(
              child: TextField(
                controller: _metin,
                minLines: 1,
                maxLines: 3,
                decoration: InputDecoration(hintText: widget.ipucu),
              ),
            ),
            const SizedBox(width: MyosaSpacing.sm),
            IconButton.filled(
              tooltip: AppLocalizations.of(context).send,
              onPressed: _gonderiliyor ? null : _gonder,
              icon: const MyosaIkon(MyosaIcons.gonder),
            ),
          ],
        ),
      ),
    );
  }
}

// Raporlar ----------------------------------------------------------------------------

class ReportsScreen extends ConsumerWidget {
  const ReportsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreReports)),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () async {
          final ok = await ref
              .read(careViewModelProvider.notifier)
              .raporOlustur();
          if (!ok && context.mounted) hataGoster(context);
        },
        icon: const MyosaIkon(MyosaIcons.rapor),
        label: Text(l10n.reportCreate),
      ),
      body: AsyncView<List<Rapor>>(
        value: ref.watch(raporlarProvider),
        builder: (raporlar) => raporlar.isEmpty
            ? EmptyState(icon: MyosaIcons.rapor, message: l10n.reportsEmpty)
            : ListView(
                padding: const EdgeInsets.all(MyosaSpacing.md),
                children: [
                  Text(
                    l10n.reportDisclaimer,
                    style: const TextStyle(color: MyosaColors.ikincil),
                  ),
                  for (final r in raporlar) _RaporKarti(rapor: r),
                ],
              ),
      ),
    );
  }
}

class _RaporKarti extends StatelessWidget {
  const _RaporKarti({required this.rapor});

  final Rapor rapor;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final uyarilar = rapor.uyariSayilari;
    return Padding(
      padding: const EdgeInsets.only(top: MyosaSpacing.md),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(MyosaSpacing.md),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '${rapor.aksamRaporu ? l10n.reportEvening : l10n.reportWeekly} · ${Bicim.gun(rapor.aralikBas)}',
                style: Theme.of(context).textTheme.titleMedium
                    ?.copyWith(fontWeight: FontWeight.w600),
              ),
              if (rapor.ozet != null) ...[
                const SizedBox(height: MyosaSpacing.sm),
                Text(rapor.ozet!),
              ],
              if (uyarilar.isNotEmpty) ...[
                SectionTitle(l10n.reportAlerts),
                Wrap(
                  spacing: MyosaSpacing.sm,
                  runSpacing: MyosaSpacing.sm,
                  children: [
                    for (final (seviye, adet) in uyarilar)
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          SeviyeCipi(seviye: seviye),
                          const SizedBox(width: MyosaSpacing.xs),
                          Text(l10n.reportAlertCount(adet)),
                        ],
                      ),
                  ],
                ),
              ],
              if (rapor.oneriler.isNotEmpty) ...[
                SectionTitle(l10n.reportSuggestions),
                for (final o in rapor.oneriler) Text('• $o'),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
