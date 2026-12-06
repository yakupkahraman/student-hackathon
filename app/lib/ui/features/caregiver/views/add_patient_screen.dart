import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../domain/models/hasta.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/form_widgets.dart';
import '../view_models/add_patient_view_model.dart';

/// Refakatçinin bağlı hastası yokken gördüğü ekran: yakınını ekler, kodu ona verir.
class AddPatientScreen extends ConsumerStatefulWidget {
  const AddPatientScreen({super.key});

  @override
  ConsumerState<AddPatientScreen> createState() => _AddPatientScreenState();
}

class _AddPatientScreenState extends ConsumerState<AddPatientScreen> {
  final _ad = TextEditingController();
  final _takmaAd = TextEditingController();
  var _evre = Evre.hafif;

  @override
  void dispose() {
    _ad.dispose();
    _takmaAd.dispose();
    super.dispose();
  }

  void _gonder() => ref
      .read(addPatientViewModelProvider.notifier)
      .kodOlustur(gercekAd: _ad.text, takmaAd: _takmaAd.text, evre: _evre);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final durum = ref.watch(addPatientViewModelProvider);
    final metin = Theme.of(context).textTheme;

    if (durum.durum == HastaEkleDurumu.kodHazir) {
      return AuthIskeleti(
        baslik: l10n.inviteTitle,
        altBaslik: l10n.inviteBody(durum.ilkAd ?? ''),
        children: [
          // Kod kâğıda yazılıp verilecek: büyük, aralıklı, seçilip kopyalanabilir.
          Container(
            padding: const EdgeInsets.symmetric(vertical: MyosaSpacing.xl),
            decoration: BoxDecoration(
              color: MyosaColors.kartKum,
              borderRadius: BorderRadius.circular(MyosaRadius.kart),
            ),
            child: SelectableText(
              durum.kod ?? '',
              textAlign: TextAlign.center,
              style: metin.displayMedium?.copyWith(
                letterSpacing: MyosaSpacing.md,
              ),
            ),
          ),
          const SizedBox(height: MyosaSpacing.lg),
          Row(
            children: [
              const SizedBox.square(
                dimension: MyosaSizes.ikonKucuk,
                child: CircularProgressIndicator(
                  strokeWidth: MyosaSizes.cizgiOdak,
                ),
              ),
              const SizedBox(width: MyosaSpacing.md),
              Expanded(
                child: Text(
                  l10n.inviteWaiting,
                  style: metin.bodyMedium?.copyWith(color: MyosaColors.ikincil),
                ),
              ),
            ],
          ),
          const SizedBox(height: MyosaSpacing.xl),
          OutlinedButton(
            onPressed: ref.read(addPatientViewModelProvider.notifier).yeniKod,
            child: Text(l10n.inviteNewCode),
          ),
        ],
      );
    }

    final hata = switch (durum.durum) {
      HastaEkleDurumu.eksik => l10n.addPatientMissing,
      HastaEkleDurumu.hata => l10n.genericError,
      _ => null,
    };

    return AuthIskeleti(
      baslik: l10n.addPatientTitle,
      altBaslik: l10n.addPatientSubtitle,
      children: [
        TextField(
          controller: _ad,
          style: authGirdiYazisi,
          textCapitalization: TextCapitalization.words,
          textInputAction: TextInputAction.next,
          decoration: InputDecoration(labelText: l10n.addPatientName),
        ),
        const SizedBox(height: MyosaSpacing.md),
        TextField(
          controller: _takmaAd,
          style: authGirdiYazisi,
          textCapitalization: TextCapitalization.words,
          textInputAction: TextInputAction.done,
          decoration: InputDecoration(
            labelText: l10n.addPatientNickname,
            helperText: l10n.addPatientNicknameHelp,
            helperMaxLines: 3,
          ),
        ),
        const SizedBox(height: MyosaSpacing.lg),
        Text(
          l10n.addPatientNeed,
          style: metin.bodyMedium?.copyWith(
            color: MyosaColors.ikincil,
            fontWeight: FontWeight.w500,
          ),
        ),
        const SizedBox(height: MyosaSpacing.sm),
        SegmentedButton<Evre>(
          showSelectedIcon: false,
          segments: [
            ButtonSegment(value: Evre.hafif, label: Text(l10n.needLow)),
            ButtonSegment(value: Evre.orta, label: Text(l10n.needMid)),
            ButtonSegment(value: Evre.ileri, label: Text(l10n.needHigh)),
          ],
          selected: {_evre},
          onSelectionChanged: (secim) => setState(() => _evre = secim.first),
        ),
        const SizedBox(height: MyosaSpacing.xl),
        if (hata != null) FormMesaji(metin: hata),
        AnaButon(
          etiket: l10n.addPatientSubmit,
          yukleniyor: durum.durum == HastaEkleDurumu.gonderiliyor,
          onPressed: _gonder,
        ),
      ],
    );
  }
}
