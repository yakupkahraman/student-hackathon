import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../config/constants.dart';
import '../../../../domain/use_cases/patient_runtime.dart';
import '../../../../utils/turkce.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../../../core/widgets/myosa_logo.dart';
import '../view_models/patient_home_view_model.dart';
import 'patient_content.dart';

/// Hasta ekranı. Bölgeler hep aynı yerde: başlık, sohbet, mesaj kutusu, alt iki düğme (§9.4).
/// Yalnızca sohbet alanının içi değişir.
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
          padding: const EdgeInsets.fromLTRB(
            MyosaSpacing.lg,
            MyosaSpacing.xs,
            MyosaSpacing.lg,
            MyosaSpacing.md,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _Baslik(
                cagri: l10n.patientCall(
                  belirtmeHali(durum.refakatci?.kisaAd ?? l10n.patientFamily),
                ),
                onAra: durum.refakatci?.telefon == null
                    ? null
                    : () async {
                        if (!await vm.refakatciyiAra() && context.mounted) {
                          hataGoster(context);
                        }
                      },
                onAcil: () async {
                  if (!await vm.acilBaslat() && context.mounted) {
                    hataGoster(context);
                  }
                },
              ),
              Expanded(child: PatientContent(durum: durum)),
              const SizedBox(height: MyosaSpacing.sm),
              _MesajKutusu(
                dinliyor: durum.dinliyor,
                onKonus: vm.konusDugmesi,
                onYaz: vm.metinGonder,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Sohbet uygulamalarındaki gibi üst çubuk: marka solda, yakını arama ve acil sağda.
/// Saat ve tarih sohbetten dikkati çalıyordu; acil her an görünür kalır.
class _Baslik extends ConsumerWidget {
  const _Baslik({
    required this.cagri,
    required this.onAra,
    required this.onAcil,
  });

  final String cagri;
  final VoidCallback? onAra;
  final VoidCallback onAcil;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return SizedBox(
      height: MyosaSizes.baslikButon,
      child: Row(
        children: [
          // Düğme eklemeden hesap sayfasına giriş: logo zaten hep aynı yerde.
          Semantics(
            button: true,
            label: l10n.patientAccountOpen,
            child: InkWell(
              borderRadius: BorderRadius.circular(MyosaRadius.kose),
              onTap: () => showModalBottomSheet<void>(
                context: context,
                builder: (_) => const _HesapSayfasi(),
              ),
              child: ExcludeSemantics(
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    vertical: MyosaSpacing.xs,
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const MyosaIsaret(boyut: MyosaSizes.ikonOrta),
                      const SizedBox(width: MyosaSpacing.sm),
                      Text(
                        l10n.appTitle,
                        style: Theme.of(context).textTheme.titleLarge,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
          const Spacer(),
          Tooltip(
            message: cagri,
            child: OutlinedButton(
              style: OutlinedButton.styleFrom(
                minimumSize: const Size.square(MyosaSizes.baslikButon),
                padding: EdgeInsets.zero,
              ),
              onPressed: onAra,
              child: Semantics(
                label: cagri,
                child: const MyosaIkon(MyosaIcons.ara, size: MyosaSizes.ikon),
              ),
            ),
          ),
          const SizedBox(width: MyosaSpacing.sm),
          _AcilDugmesi(
            etiket: l10n.patientEmergency,
            ipucu: l10n.patientEmergencyHold,
            onTetik: onAcil,
          ),
        ],
      ),
    );
  }
}

/// Hastanın kim olduğu, bağlı yakını ve çıkış. Çıkış onay ister: anonim oturum kapanınca
/// aynı hesaba ancak yeni bir kodla dönülür.
class _HesapSayfasi extends ConsumerWidget {
  const _HesapSayfasi();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final metin = Theme.of(context).textTheme;
    final durum = ref.watch(patientHomeStateProvider);
    final yakin = durum.refakatci;
    const govde = TextStyle(fontSize: MyosaTextSize.hastaGovde);

    Future<void> cikis() async {
      final onay = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text(l10n.patientSignOutTitle),
          content: Text(l10n.patientSignOutBody, style: govde),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: Text(l10n.cancel),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: Text(l10n.signOut),
            ),
          ],
        ),
      );
      if (onay != true || !context.mounted) return;
      Navigator.pop(context);
      await ref.read(patientHomeViewModelProvider.notifier).cikisYap();
    }

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
          MyosaSpacing.lg,
          0,
          MyosaSpacing.lg,
          MyosaSpacing.lg,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.patientAccountTitle, style: metin.headlineMedium),
            const SizedBox(height: MyosaSpacing.lg),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(MyosaSpacing.md),
                child: Row(
                  children: [
                    const MyosaIkon(
                      MyosaIcons.kendim,
                      size: MyosaSizes.ikonOrta,
                    ),
                    const SizedBox(width: MyosaSpacing.md),
                    Expanded(
                      child: Text(durum.hasta?.gercekAd ?? '', style: govde),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: MyosaSpacing.sm),
            Card(
              color: MyosaColors.kartMavi,
              child: Padding(
                padding: const EdgeInsets.all(MyosaSpacing.md),
                child: Row(
                  children: [
                    const MyosaIkon(
                      MyosaIcons.refakatci,
                      size: MyosaSizes.ikonOrta,
                    ),
                    const SizedBox(width: MyosaSpacing.md),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            l10n.patientYourCaregiver,
                            style: govde.copyWith(color: MyosaColors.ikincil),
                          ),
                          Text(
                            yakin?.kisaAd ?? l10n.patientNoCaregiver,
                            style: govde.copyWith(fontWeight: FontWeight.w600),
                          ),
                          if (yakin?.telefon != null)
                            Text(yakin!.telefon!, style: govde),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: MyosaSpacing.lg),
            SizedBox(
              height: MyosaSizes.hastaButonYukseklik,
              child: OutlinedButton.icon(
                onPressed: cikis,
                icon: const MyosaIkon(MyosaIcons.cikis),
                label: Text(
                  l10n.signOut,
                  style: const TextStyle(fontSize: MyosaTextSize.hastaButon),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Sohbet uygulamalarındaki gibi tek kutu: yazınca gönder, boşken mikrofon.
class _MesajKutusu extends StatefulWidget {
  const _MesajKutusu({
    required this.dinliyor,
    required this.onKonus,
    required this.onYaz,
  });

  final bool dinliyor;
  final VoidCallback onKonus;
  final Future<void> Function(String metin) onYaz;

  @override
  State<_MesajKutusu> createState() => _MesajKutusuState();
}

class _MesajKutusuState extends State<_MesajKutusu> {
  final _metin = TextEditingController();
  final _odak = FocusNode();

  @override
  void initState() {
    super.initState();
    // Düğme metin varken gönder, yokken mikrofon olur.
    _metin.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _metin.dispose();
    _odak.dispose();
    super.dispose();
  }

  void _gonder() {
    final metin = _metin.text.trim();
    if (metin.isEmpty) return;
    _metin.clear();
    _odak.unfocus();
    widget.onYaz(metin);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final yaziVar = _metin.text.trim().isNotEmpty;
    final dinliyor = widget.dinliyor;

    final (ikon, etiket, onPressed) = switch ((yaziVar, dinliyor)) {
      (true, _) => (MyosaIcons.gonder, l10n.patientSend, _gonder),
      (false, true) => (
        MyosaIcons.dinliyor,
        l10n.patientListening,
        widget.onKonus,
      ),
      (false, false) => (MyosaIcons.konus, l10n.patientTalk, widget.onKonus),
    };

    return Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        // Auth ekranlarındaki alt çizgili alan: tema stilinin aynısı, kutu yok.
        Expanded(
          child: TextField(
            controller: _metin,
            focusNode: _odak,
            enabled: !dinliyor,
            textInputAction: TextInputAction.send,
            textCapitalization: TextCapitalization.sentences,
            minLines: 1,
            maxLines: 4,
            onSubmitted: (_) => _gonder(),
            style: const TextStyle(fontSize: MyosaTextSize.hastaGovde),
            decoration: InputDecoration(
              hintText: dinliyor
                  ? l10n.patientListeningHint
                  : l10n.patientTypeHint,
              hintStyle: const TextStyle(
                fontSize: MyosaTextSize.hastaGovde,
                color: MyosaColors.ikincil,
              ),
            ),
          ),
        ),
        const SizedBox(width: MyosaSpacing.md),
        // Normalde mavi, dinlerken mürekkep; durum ayrıca ikon ve alandaki yazıyla da belli.
        Tooltip(
          message: etiket,
          child: FilledButton(
            style: FilledButton.styleFrom(
              minimumSize: const Size.square(MyosaSizes.mesajKutusu),
              padding: EdgeInsets.zero,
              backgroundColor: dinliyor && !yaziVar
                  ? MyosaColors.murekkep
                  : null,
              side: dinliyor && !yaziVar
                  ? const BorderSide(color: MyosaColors.murekkep)
                  : null,
            ),
            onPressed: onPressed,
            child: Semantics(
              label: etiket,
              child: MyosaIkon(ikon, size: MyosaSizes.ikonOrta),
            ),
          ),
        ),
      ],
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
    reverseDuration: Sureler.acilBirak,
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
            height: MyosaSizes.baslikButon,
            decoration: BoxDecoration(
              color: MyosaColors.uyariKirmizi,
              borderRadius: BorderRadius.circular(MyosaRadius.kose),
            ),
            clipBehavior: Clip.antiAlias,
            child: Stack(
              alignment: Alignment.center,
              children: [
                Positioned.fill(
                  child: FractionallySizedBox(
                    alignment: Alignment.centerLeft,
                    widthFactor: _ilerleme.value,
                    child: const ColoredBox(color: MyosaColors.acilDolgu),
                  ),
                ),
                // Boşluk yalnızca içerikte; dolgu düğmenin kenarından kenarına uzansın.
                Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: MyosaSpacing.md,
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const MyosaIkon(
                        MyosaIcons.acil,
                        color: MyosaColors.uyariUzeri,
                        size: MyosaSizes.ikon,
                      ),
                      const SizedBox(width: MyosaSpacing.sm),
                      Text(
                        widget.etiket,
                        style: const TextStyle(
                          fontFamily: MyosaFonts.baslik,
                          color: MyosaColors.uyariUzeri,
                          fontSize: MyosaTextSize.hastaButon,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
