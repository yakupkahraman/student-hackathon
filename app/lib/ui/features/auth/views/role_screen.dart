import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../routing/routes.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/form_widgets.dart';

/// "Başlayalım"dan sonra: refakatçi hesap açar, hasta yakınının verdiği kodu girer.
class RoleScreen extends StatelessWidget {
  const RoleScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);

    return AuthIskeleti(
      baslik: l10n.roleTitle,
      altBaslik: l10n.roleSubtitle,
      alt: HesapBaglantisi(
        soru: l10n.haveAccount,
        eylem: l10n.loginSubmit,
        onPressed: () => context.pushReplacement(Routes.giris),
      ),
      children: [
        _RolKarti(
          zemin: MyosaColors.kartMavi,
          ikon: MyosaIcons.refakatci,
          baslik: l10n.roleCaregiver,
          aciklama: l10n.roleCaregiverDesc,
          onTap: () => context.push(Routes.kayit),
        ),
        const SizedBox(height: MyosaSpacing.md),
        _RolKarti(
          zemin: MyosaColors.kartYesil,
          ikon: MyosaIcons.kendim,
          baslik: l10n.rolePatient,
          aciklama: l10n.rolePatientDesc,
          onTap: () => context.push(Routes.kod),
        ),
      ],
    );
  }
}

class _RolKarti extends StatelessWidget {
  const _RolKarti({
    required this.zemin,
    required this.ikon,
    required this.baslik,
    required this.aciklama,
    required this.onTap,
  });

  final Color zemin;
  final MyosaIkonVerisi ikon;
  final String baslik;
  final String aciklama;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final metin = Theme.of(context).textTheme;

    // Pastel kart; basılınca ana buton gibi maviyle dolar.
    return OutlinedButton(
      onPressed: onTap,
      style:
          OutlinedButton.styleFrom(
            padding: const EdgeInsets.all(MyosaSpacing.lg),
            alignment: AlignmentDirectional.centerStart,
            side: BorderSide.none,
            shape: const RoundedRectangleBorder(
              borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.kart)),
            ),
          ).copyWith(
            backgroundColor: WidgetStateProperty.resolveWith(
              (s) =>
                  s.contains(WidgetState.pressed) ||
                      s.contains(WidgetState.hovered)
                  ? MyosaColors.birincil
                  : zemin,
            ),
            foregroundColor: WidgetStateProperty.resolveWith(
              (s) =>
                  s.contains(WidgetState.pressed) ||
                      s.contains(WidgetState.hovered)
                  ? MyosaColors.birincilUzeri
                  : MyosaColors.murekkep,
            ),
            overlayColor: const WidgetStatePropertyAll(Colors.transparent),
          ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          MyosaIkon(ikon, size: MyosaSizes.ikonBuyuk),
          const SizedBox(width: MyosaSpacing.md),
          Expanded(
            // Tema rollerinin rengi sabit; basılıyken zemine göre dönsün diye butonun rengi okunur.
            child: Builder(
              builder: (context) {
                final renk = DefaultTextStyle.of(context).style.color;
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      baslik,
                      style: metin.labelLarge?.copyWith(color: renk),
                    ),
                    const SizedBox(height: MyosaSpacing.xs),
                    Text(
                      aciklama,
                      style: metin.bodyMedium?.copyWith(color: renk),
                    ),
                  ],
                );
              },
            ),
          ),
          const SizedBox(width: MyosaSpacing.sm),
          const MyosaIkon(MyosaIcons.devam),
        ],
      ),
    );
  }
}
