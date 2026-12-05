import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../di/session.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../view_models/login_view_model.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _eposta = TextEditingController();
  final _sifre = TextEditingController();

  @override
  void dispose() {
    _eposta.dispose();
    _sifre.dispose();
    super.dispose();
  }

  void _gonder() => ref
      .read(loginViewModelProvider.notifier)
      .girisYap(_eposta.text, _sifre.text);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final durum = ref.watch(loginViewModelProvider);
    final oturum = ref.watch(authStateProvider).value?.session;
    final profil = ref.watch(profilProvider);
    final profilYok = oturum != null && profil.hasValue && profil.value == null;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(MyosaSpacing.lg),
            child: ConstrainedBox(
              constraints: const BoxConstraints(
                maxWidth: MyosaSizes.formGenislikMax,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    l10n.appTitle,
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.displaySmall
                        ?.copyWith(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: MyosaSpacing.sm),
                  Text(
                    l10n.loginTitle,
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: MyosaSpacing.xl),
                  if (profilYok) ...[
                    _Mesaj(metin: l10n.profileMissing),
                    const SizedBox(height: MyosaSpacing.md),
                    OutlinedButton.icon(
                      onPressed: ref
                          .read(loginViewModelProvider.notifier)
                          .cikisYap,
                      icon: const Icon(MyosaIcons.cikis),
                      label: Text(l10n.signOut),
                    ),
                  ] else ...[
                    TextField(
                      controller: _eposta,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.email],
                      decoration: InputDecoration(labelText: l10n.loginEmail),
                    ),
                    const SizedBox(height: MyosaSpacing.md),
                    TextField(
                      controller: _sifre,
                      obscureText: true,
                      textInputAction: TextInputAction.done,
                      autofillHints: const [AutofillHints.password],
                      onSubmitted: (_) => _gonder(),
                      decoration: InputDecoration(
                        labelText: l10n.loginPassword,
                      ),
                    ),
                    const SizedBox(height: MyosaSpacing.lg),
                    if (durum == GirisDurumu.hata) ...[
                      _Mesaj(metin: l10n.loginError),
                      const SizedBox(height: MyosaSpacing.md),
                    ],
                    FilledButton(
                      onPressed: durum == GirisDurumu.gonderiliyor
                          ? null
                          : _gonder,
                      child: durum == GirisDurumu.gonderiliyor
                          ? const SizedBox.square(
                              dimension: MyosaSizes.ikonKucuk,
                              child: CircularProgressIndicator(),
                            )
                          : Text(l10n.loginSubmit),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Mesaj extends StatelessWidget {
  const _Mesaj({required this.metin});

  final String metin;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        const Icon(MyosaIcons.uyari, color: MyosaColors.uyariKirmizi),
        const SizedBox(width: MyosaSpacing.sm),
        Expanded(child: Text(metin)),
      ],
    );
  }
}

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) =>
      const Scaffold(body: Center(child: CircularProgressIndicator()));
}
