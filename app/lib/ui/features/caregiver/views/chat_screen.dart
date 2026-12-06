import 'package:flutter_markdown_plus/flutter_markdown_plus.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../di/session.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/caregiver_view_models.dart';

/// Refakatçinin Myosa'ya soru sorduğu ekran ("Bugün nasıldı?").
class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({super.key});

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final _metin = TextEditingController();

  @override
  void dispose() {
    _metin.dispose();
    super.dispose();
  }

  void _gonder() {
    final metin = _metin.text;
    _metin.clear();
    ref.read(chatViewModelProvider.notifier).gonder(metin);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final durum = ref.watch(chatViewModelProvider);
    final hastaAdi = ref.watch(aktifHastaProvider).value?.kisaAd ?? '';
    final vm = ref.read(chatViewModelProvider.notifier);

    final satirlar = <Widget>[
      for (final m in durum.mesajlar)
        m.myosaMi ? _MyosaCevabi(metin: m.metin) : _Soru(metin: m.metin),
      if (durum.bekliyor) const YaziyorNoktalari(),
      if (durum.hata) _MyosaCevabi(metin: l10n.chatUnavailable, hata: true),
    ];

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: MyosaSpacing.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: satirlar.isEmpty
                ? _Karsilama(
                    hastaAdi: hastaAdi,
                    onSor: durum.bekliyor ? null : vm.gonder,
                  )
                // Hastanın sohbeti gibi alttan dolar; yeni cevap en alta yapışır.
                : ListView.separated(
                    reverse: true,
                    padding: const EdgeInsets.symmetric(
                      vertical: MyosaSpacing.lg,
                    ),
                    itemCount: satirlar.length,
                    separatorBuilder: (_, _) =>
                        const SizedBox(height: MyosaSpacing.lg),
                    itemBuilder: (_, i) => satirlar[satirlar.length - 1 - i],
                  ),
          ),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.only(
                top: MyosaSpacing.sm,
                bottom: MyosaSpacing.md,
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(
                    child: TextField(
                      controller: _metin,
                      textInputAction: TextInputAction.send,
                      textCapitalization: TextCapitalization.sentences,
                      minLines: 1,
                      maxLines: 4,
                      onSubmitted: (_) => _gonder(),
                      decoration: InputDecoration(hintText: l10n.chatHint),
                    ),
                  ),
                  const SizedBox(width: MyosaSpacing.md),
                  Tooltip(
                    message: l10n.send,
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        minimumSize: const Size.square(MyosaSizes.mesajKutusu),
                        padding: EdgeInsets.zero,
                      ),
                      onPressed: durum.bekliyor ? null : _gonder,
                      child: Semantics(
                        label: l10n.send,
                        child: const MyosaIkon(
                          MyosaIcons.gonder,
                          size: MyosaSizes.ikon,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Henüz soru yokken: başlık ve tek dokunuşla sorulacak sorular.
class _Karsilama extends StatelessWidget {
  const _Karsilama({required this.hastaAdi, required this.onSor});

  final String hastaAdi;
  final Future<void> Function(String soru)? onSor;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final metin = Theme.of(context).textTheme;
    return LayoutBuilder(
      builder: (context, kutu) => SingleChildScrollView(
        child: ConstrainedBox(
          constraints: BoxConstraints(minHeight: kutu.maxHeight),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.end,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const MyosaIkon(MyosaIcons.ai, size: MyosaSizes.ikonOrta),
              const SizedBox(height: MyosaSpacing.sm),
              Text(l10n.askTitle, style: metin.headlineMedium),
              const SizedBox(height: MyosaSpacing.xs),
              Text(
                l10n.chatEmpty(hastaAdi),
                style: metin.bodyLarge?.copyWith(color: MyosaColors.ikincil),
              ),
              const SizedBox(height: MyosaSpacing.md),
              SoruOnerileri(onSor: onSor),
              const SizedBox(height: MyosaSpacing.lg),
            ],
          ),
        ),
      ),
    );
  }
}

/// Hazır sorular. Ana sayfadaki "Myosa'ya sor" kartı da aynılarını gösterir.
class SoruOnerileri extends StatelessWidget {
  const SoruOnerileri({super.key, required this.onSor, this.tekSatir = false});

  final Future<void> Function(String soru)? onSor;

  /// Ana sayfa kartında yer kaplamasın diye öneriler tek satırda yana kayar.
  final bool tekSatir;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final dugmeler = [
      for (final soru in [l10n.askHowWasDay, l10n.askMeds, l10n.askWhere])
        OutlinedButton(
          style: OutlinedButton.styleFrom(
            minimumSize: const Size(0, MyosaSizes.dokunmaMin),
            padding: const EdgeInsets.symmetric(horizontal: MyosaSpacing.md),
            // Düğme teması `inherit: true` stil bekler; temanın gövde stili (inherit: false)
            // verilirse durum geçişinde Flutter iki stili karıştıramayıp hata verir.
            textStyle: const TextStyle(
              fontFamily: MyosaFonts.govde,
              fontSize: MyosaTextSize.govde,
              fontWeight: FontWeight.w600,
            ),
            shape: const RoundedRectangleBorder(
              borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.tam)),
            ),
            side: BorderSide.none,
            backgroundColor: MyosaColors.yuzey,
          ),
          onPressed: onSor == null ? null : () => onSor!(soru),
          child: Text(soru),
        ),
    ];
    if (!tekSatir) {
      return Wrap(
        spacing: MyosaSpacing.sm,
        runSpacing: MyosaSpacing.sm,
        children: dugmeler,
      );
    }
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      clipBehavior: Clip.none,
      child: Row(
        children: [
          for (final (i, d) in dugmeler.indexed) ...[
            if (i > 0) const SizedBox(width: MyosaSpacing.sm),
            d,
          ],
        ],
      ),
    );
  }
}

/// Refakatçinin sorusu: sağda, marka mavisi balon (hastanın sözüyle aynı biçim).
class _Soru extends StatelessWidget {
  const _Soru({required this.metin});

  final String metin;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: AlignmentDirectional.centerEnd,
      child: FractionallySizedBox(
        widthFactor: MyosaSizes.balonGenislikOrani,
        alignment: AlignmentDirectional.centerEnd,
        child: Align(
          alignment: AlignmentDirectional.centerEnd,
          child: Container(
            padding: const EdgeInsets.symmetric(
              horizontal: MyosaSpacing.md,
              vertical: MyosaSpacing.sm,
            ),
            decoration: BoxDecoration(
              color: MyosaColors.birincil,
              borderRadius: BorderRadius.circular(MyosaRadius.kart),
            ),
            child: Text(
              metin,
              style: Theme.of(context).textTheme.bodyLarge
                  ?.copyWith(color: MyosaColors.birincilUzeri, height: 1.35),
            ),
          ),
        ),
      ),
    );
  }
}

/// Myosa'nın cevabı: balonsuz, büyük yazı; okunacak asıl metin bu.
class _MyosaCevabi extends StatelessWidget {
  const _MyosaCevabi({required this.metin, this.hata = false});

  final String metin;
  final bool hata;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final stil = tema.textTheme.titleLarge?.copyWith(
      fontWeight: FontWeight.w500,
      height: 1.3,
    );
    // Refakatçi cevapları kalın yazı ve madde listesi içerebiliyor; düz Text bunları yıldız olarak gösterirdi.
    // fromTheme Flutter'ın eski Material ThemeData'sını bekliyor (material_ui'ninkini değil);
    // bu yüzden stiller doğrudan verilir.
    final markdownStili = MarkdownStyleSheet(
      p: stil,
      listBullet: stil,
      strong: stil?.copyWith(fontWeight: FontWeight.w700),
      em: stil?.copyWith(fontStyle: FontStyle.italic),
      h1: tema.textTheme.headlineSmall,
      h2: tema.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
      h3: tema.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
      blockSpacing: MyosaSpacing.sm,
      listIndent: MyosaSpacing.lg,
    );
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: MyosaSpacing.xs),
          child: MyosaIkon(
            hata ? MyosaIcons.uyari : MyosaIcons.ai,
            size: MyosaSizes.ikon,
            color: hata ? MyosaColors.uyariTuruncu : MyosaColors.birincil,
          ),
        ),
        const SizedBox(width: MyosaSpacing.sm),
        Expanded(
          child: MarkdownBody(data: metin, styleSheet: markdownStili),
        ),
      ],
    );
  }
}
