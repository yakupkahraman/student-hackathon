import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../config/constants.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/tokens.dart';
import '../view_models/code_view_model.dart';
import '../../../core/widgets/form_widgets.dart';

/// Hastanın tek adımlık girişi: yakınının verdiği 6 haneli kod.
class CodeScreen extends ConsumerStatefulWidget {
  const CodeScreen({super.key});

  @override
  ConsumerState<CodeScreen> createState() => _CodeScreenState();
}

class _CodeScreenState extends ConsumerState<CodeScreen> {
  final _kod = TextEditingController();

  @override
  void dispose() {
    _kod.dispose();
    super.dispose();
  }

  void _gonder() => ref.read(codeViewModelProvider.notifier).baglan(_kod.text);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final durum = ref.watch(codeViewModelProvider);
    final metin = Theme.of(context).textTheme;

    final hata = switch (durum) {
      KodDurumu.eksik => l10n.codeShort,
      KodDurumu.gecersiz => l10n.codeInvalid,
      KodDurumu.hata => l10n.genericError,
      _ => null,
    };

    return AuthIskeleti(
      baslik: l10n.codeTitle,
      altBaslik: l10n.codeSubtitle,
      children: [
        TextField(
          controller: _kod,
          autofocus: true,
          textAlign: TextAlign.center,
          keyboardType: TextInputType.number,
          textInputAction: TextInputAction.done,
          autofillHints: const [AutofillHints.oneTimeCode],
          inputFormatters: [
            FilteringTextInputFormatter.digitsOnly,
            LengthLimitingTextInputFormatter(baglantiKoduUzunluk),
          ],
          // Rakamlar büyük ve aralıklı: yaşlı bir göz kâğıttaki kodla tek tek karşılaştırabilsin.
          style: metin.displayMedium?.copyWith(
            fontSize: MyosaTextSize.kod,
            letterSpacing: MyosaSpacing.md,
          ),
          onSubmitted: (_) => _gonder(),
          decoration: InputDecoration(labelText: l10n.codeLabel),
        ),
        const SizedBox(height: MyosaSpacing.xl),
        if (hata != null) FormMesaji(metin: hata),
        AnaButon(
          etiket: l10n.codeSubmit,
          yukleniyor: durum == KodDurumu.gonderiliyor,
          onPressed: _gonder,
        ),
      ],
    );
  }
}
