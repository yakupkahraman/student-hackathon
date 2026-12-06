import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../di/session.dart';
import '../../../../routing/routes.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../view_models/login_view_model.dart';
import '../../../core/widgets/form_widgets.dart';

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

    return AuthIskeleti(
      baslik: l10n.loginTitle,
      altBaslik: l10n.loginSubtitle,
      alt: profilYok
          ? null
          : HesapBaglantisi(
              soru: l10n.noAccount,
              eylem: l10n.signupSubmit,
              onPressed: () => context.pushReplacement(Routes.kayit),
            ),
      children: [
        if (profilYok) ...[
          FormMesaji(metin: l10n.profileMissing),
          OutlinedButton.icon(
            onPressed: ref.read(loginViewModelProvider.notifier).cikisYap,
            icon: const MyosaIkon(MyosaIcons.cikis),
            label: Text(l10n.signOut),
          ),
        ] else ...[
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
            autofillHints: const [AutofillHints.password],
            onSubmitted: (_) => _gonder(),
            decoration: InputDecoration(labelText: l10n.loginPassword),
          ),
          const SizedBox(height: MyosaSpacing.xl),
          if (durum == GirisDurumu.hata) FormMesaji(metin: l10n.loginError),
          AnaButon(
            etiket: l10n.loginSubmit,
            yukleniyor: durum == GirisDurumu.gonderiliyor,
            onPressed: _gonder,
          ),
        ],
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
