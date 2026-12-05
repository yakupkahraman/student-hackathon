import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../config/constants.dart';
import '../../../../di/providers.dart';
import '../../../../domain/use_cases/patient_runtime.dart';
import '../../../../utils/turkce.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/patient_home_view_model.dart';
import 'patient_content.dart';

/// Hasta ekranı. Düzen hiç değişmez: üst bilgi, içerik alanı, KONUŞ, alt iki düğme (§9.4).
class PatientHomeScreen extends ConsumerWidget {
  const PatientHomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Heartbeat, ilaç hatırlatmaları ve (açıksa) konum gönderimi ekran açıkken çalışır.
    ref.watch(patientRuntimeProvider);
    final durum = ref.watch(patientHomeStateProvider);
    final vm = ref.read(patientHomeViewModelProvider.notifier);
    final l10n = AppLocalizations.of(context);

    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(MyosaSpacing.md),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _UstBilgi(durum: durum),
              const SizedBox(height: MyosaSpacing.md),
              Expanded(
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(MyosaSpacing.lg),
                    child: PatientContent(durum: durum),
                  ),
                ),
              ),
              const SizedBox(height: MyosaSpacing.lg),
              Center(
                child: _KonusDugmesi(
                  dinliyor: durum.dinliyor,
                  onPressed: vm.konusDugmesi,
                ),
              ),
              const SizedBox(height: MyosaSpacing.lg),
              Row(
                children: [
                  Expanded(
                    child: _HastaDugmesi(
                      ikon: MyosaIcons.ara,
                      etiket: l10n.patientCall(
                        belirtmeHali(
                          durum.refakatci?.kisaAd ?? l10n.patientFamily,
                        ),
                      ),
                      onPressed: durum.refakatci?.telefon == null
                          ? null
                          : () async {
                              if (!await vm.refakatciyiAra() &&
                                  context.mounted) {
                                hataGoster(context);
                              }
                            },
                    ),
                  ),
                  const SizedBox(width: MyosaSpacing.md),
                  Expanded(
                    child: _AcilDugmesi(
                      etiket: l10n.patientEmergency,
                      ipucu: l10n.patientEmergencyHold,
                      onTetik: () async {
                        if (!await vm.acilBaslat() && context.mounted) {
                          hataGoster(context);
                        }
                      },
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _UstBilgi extends ConsumerWidget {
  const _UstBilgi({required this.durum});

  final PatientHomeState durum;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final plan = durum.siradakiPlan;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                Bicim.saat(durum.simdi),
                style: const TextStyle(
                  fontSize: MyosaTextSize.hastaSaat,
                  fontWeight: FontWeight.w600,
                  height: 1.1,
                ),
              ),
              Text(
                Bicim.gun(durum.simdi),
                style: const TextStyle(fontSize: MyosaTextSize.hastaGovde),
              ),
              const SizedBox(height: MyosaSpacing.xs),
              Row(
                children: [
                  const Icon(MyosaIcons.takvim, size: MyosaSizes.ikon),
                  const SizedBox(width: MyosaSpacing.sm),
                  Expanded(
                    child: Text(
                      plan == null
                          ? l10n.patientNoPlan
                          : l10n.patientNextPlan(
                              Bicim.saat(plan.baslangic),
                              plan.baslik,
                            ),
                      style: const TextStyle(
                        fontSize: MyosaTextSize.hastaGovde,
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
        // Küçük ve köşede: hastanın yanlışlıkla basması zor, ama demo için gerekli.
        IconButton(
          tooltip: l10n.signOut,
          icon: const Icon(MyosaIcons.cikis, color: MyosaColors.ikincil),
          onPressed: () => ref.read(authRepositoryProvider).cikisYap(),
        ),
      ],
    );
  }
}

class _KonusDugmesi extends StatelessWidget {
  const _KonusDugmesi({required this.dinliyor, required this.onPressed});

  final bool dinliyor;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return SizedBox.square(
      dimension: MyosaSizes.konusButonCap,
      child: FilledButton(
        style: FilledButton.styleFrom(
          shape: const CircleBorder(),
          backgroundColor: dinliyor
              ? MyosaColors.murekkep
              : MyosaColors.birincil,
        ),
        onPressed: onPressed,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              dinliyor ? MyosaIcons.dinliyor : MyosaIcons.konus,
              size: MyosaSizes.ikonBuyuk,
            ),
            Text(
              dinliyor ? l10n.patientListening : l10n.patientTalk,
              style: const TextStyle(
                fontSize: MyosaTextSize.hastaButon,
                fontWeight: FontWeight.w700,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _HastaDugmesi extends StatelessWidget {
  const _HastaDugmesi({
    required this.ikon,
    required this.etiket,
    required this.onPressed,
  });

  final IconData ikon;
  final String etiket;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: MyosaSizes.hastaButonYukseklik,
      child: OutlinedButton.icon(
        style: OutlinedButton.styleFrom(
          backgroundColor: MyosaColors.yuzey,
          foregroundColor: MyosaColors.murekkep,
          textStyle: const TextStyle(
            fontSize: MyosaTextSize.hastaButon,
            fontWeight: FontWeight.w600,
          ),
        ),
        onPressed: onPressed,
        icon: Icon(ikon, size: MyosaSizes.ikon),
        label: FittedBox(child: Text(etiket)),
      ),
    );
  }
}

/// Yanlışlıkla dokunmaya karşı 2 saniye basılı tutulunca tetiklenir (§7.1).
class _AcilDugmesi extends StatefulWidget {
  const _AcilDugmesi({
    required this.etiket,
    required this.ipucu,
    required this.onTetik,
  });

  final String etiket;
  final String ipucu;
  final VoidCallback onTetik;

  @override
  State<_AcilDugmesi> createState() => _AcilDugmesiState();
}

class _AcilDugmesiState extends State<_AcilDugmesi>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ilerleme = AnimationController(
    vsync: this,
    duration: Sureler.acilBasiliTut,
  )..addStatusListener(_durumDegisti);

  void _durumDegisti(AnimationStatus durum) {
    if (durum == AnimationStatus.completed) {
      widget.onTetik();
      _ilerleme.reset();
    }
  }

  @override
  void dispose() {
    _ilerleme.dispose();
    super.dispose();
  }

  void _birak() {
    if (_ilerleme.isAnimating) {
      unawaited(_ilerleme.reverse());
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(widget.ipucu)));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: '${widget.etiket}. ${widget.ipucu}',
      child: GestureDetector(
        onTapDown: (_) => _ilerleme.forward(),
        onTapUp: (_) => _birak(),
        onTapCancel: _birak,
        child: AnimatedBuilder(
          animation: _ilerleme,
          builder: (context, _) => Container(
            height: MyosaSizes.hastaButonYukseklik,
            decoration: BoxDecoration(
              color: MyosaColors.uyariKirmizi,
              borderRadius: BorderRadius.circular(MyosaRadius.sm),
            ),
            clipBehavior: Clip.antiAlias,
            child: Stack(
              alignment: Alignment.center,
              children: [
                Positioned.fill(
                  child: FractionallySizedBox(
                    alignment: Alignment.centerLeft,
                    widthFactor: _ilerleme.value,
                    child: const ColoredBox(color: MyosaColors.murekkep),
                  ),
                ),
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(
                      MyosaIcons.acil,
                      color: MyosaColors.uyariUzeri,
                      size: MyosaSizes.ikon,
                    ),
                    const SizedBox(width: MyosaSpacing.sm),
                    Text(
                      widget.etiket,
                      style: const TextStyle(
                        color: MyosaColors.uyariUzeri,
                        fontSize: MyosaTextSize.hastaButon,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
