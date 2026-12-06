import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../routing/routes.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/myosa_logo.dart';
import '../../../core/widgets/form_widgets.dart';

class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final metin = Theme.of(context).textTheme;

    return Scaffold(
      body: SafeArea(
        child: LayoutBuilder(
          // Küçük ekranda ya da büyük yazı boyutunda kaydırılabilir; yoksa içerik kırpılır.
          builder: (context, kisit) => SingleChildScrollView(
            child: ConstrainedBox(
              constraints: BoxConstraints(minHeight: kisit.maxHeight),
              child: IntrinsicHeight(
                child: Padding(
                  padding: const EdgeInsets.all(MyosaSpacing.lg),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        l10n.appTitle,
                        textAlign: TextAlign.center,
                        style: metin.titleLarge,
                      ),
                      const Spacer(),
                      // Dekor: adı zaten yazı olarak ekranda.
                      const Center(
                        child: MyosaIsaret(
                          boyut: MyosaSizes.karsilamaIsaret,
                          acilsin: true,
                        ),
                      ),
                      const Spacer(),
                      Semantics(
                        header: true,
                        child: Text(
                          l10n.welcomeTagline,
                          textAlign: TextAlign.center,
                          style: metin.displayMedium,
                        ),
                      ),
                      const SizedBox(height: MyosaSpacing.md),
                      Text(
                        l10n.welcomeSubtitle,
                        textAlign: TextAlign.center,
                        style: metin.bodyLarge?.copyWith(
                          color: MyosaColors.ikincil,
                        ),
                      ),
                      const SizedBox(height: MyosaSpacing.xxl),
                      AnaButon(
                        etiket: l10n.welcomeStart,
                        onPressed: () => context.push(Routes.rol),
                      ),
                      const SizedBox(height: MyosaSpacing.sm),
                      HesapBaglantisi(
                        soru: l10n.haveAccount,
                        eylem: l10n.loginSubmit,
                        onPressed: () => context.push(Routes.giris),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
