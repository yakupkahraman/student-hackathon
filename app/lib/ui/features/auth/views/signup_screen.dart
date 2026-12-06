import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../config/constants.dart';
import '../../../../routing/routes.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/tokens.dart';
import '../view_models/signup_view_model.dart';
import '../../../core/widgets/form_widgets.dart';

class SignupScreen extends ConsumerStatefulWidget {
  const SignupScreen({super.key});

  @override
  ConsumerState<SignupScreen> createState() => _SignupScreenState();
}

class _SignupScreenState extends ConsumerState<SignupScreen> {
  final _ad = TextEditingController();
  final _telefon = TextEditingController();
  final _eposta = TextEditingController();
  final _sifre = TextEditingController();

  @override
  void dispose() {
    _ad.dispose();
    _telefon.dispose();
    _eposta.dispose();
    _sifre.dispose();
    super.dispose();
  }

  void _gonder() => ref
      .read(signupViewModelProvider.notifier)
      .kayitOl(
        ad: _ad.text,
        telefon: _telefon.text,
        eposta: _eposta.text,
        sifre: _sifre.text,
      );

  void _giriseGec() => context.pushReplacement(Routes.giris);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final durum = ref.watch(signupViewModelProvider);

    if (durum.durum == KayitDurumu.onayBekliyor) {
      return AuthIskeleti(
        baslik: l10n.signupCheckEmailTitle,
        altBaslik: l10n.signupCheckEmail(durum.eposta ?? ''),
        children: [AnaButon(etiket: l10n.loginSubmit, onPressed: _giriseGec)],
      );
    }

    final hata = switch (durum.durum) {
      KayitDurumu.eksikBilgi => l10n.signupMissing,
      KayitDurumu.kisaSifre => l10n.signupShortPassword(sifreMinUzunluk),
      KayitDurumu.hata => l10n.signupError,
      _ => null,
    };

    return AuthIskeleti(
      baslik: l10n.signupTitle,
      altBaslik: l10n.signupSubtitle,
      alt: HesapBaglantisi(
        soru: l10n.haveAccount,
        eylem: l10n.loginSubmit,
        onPressed: _giriseGec,
      ),
      children: [
        TextField(
          controller: _ad,
          style: authGirdiYazisi,
          textCapitalization: TextCapitalization.words,
          textInputAction: TextInputAction.next,
          autofillHints: const [AutofillHints.name],
          decoration: InputDecoration(labelText: l10n.signupName),
        ),
        const SizedBox(height: MyosaSpacing.md),
        TextField(
          controller: _telefon,
          style: authGirdiYazisi,
          keyboardType: TextInputType.phone,
          textInputAction: TextInputAction.next,
          autofillHints: const [AutofillHints.telephoneNumber],
          decoration: InputDecoration(
            labelText: l10n.signupPhone,
            helperText: l10n.signupPhoneHint,
            helperMaxLines: 2,
          ),
        ),
        const SizedBox(height: MyosaSpacing.md),
        TextField(
          controller: _eposta,
          style: authGirdiYazisi,
          keyboardType: TextInputType.emailAddress,
          textInputAction: TextInputAction.next,
          autofillHints: const [AutofillHints.email],
          decoration: InputDecoration(labelText: l10n.loginEmail),
        ),
        const SizedBox(height: MyosaSpacing.md),
        TextField(
          controller: _sifre,
          style: authGirdiYazisi,
          obscureText: true,
          textInputAction: TextInputAction.done,
          autofillHints: const [AutofillHints.newPassword],
          onSubmitted: (_) => _gonder(),
          decoration: InputDecoration(
            labelText: l10n.loginPassword,
            helperText: l10n.signupPasswordHint(sifreMinUzunluk),
          ),
        ),
        const SizedBox(height: MyosaSpacing.xl),
        if (hata != null) FormMesaji(metin: hata),
        AnaButon(
          etiket: l10n.signupSubmit,
          yukleniyor: durum.durum == KayitDurumu.gonderiliyor,
          onPressed: _gonder,
        ),
      ],
    );
  }
}
