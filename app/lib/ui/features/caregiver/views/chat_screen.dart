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
    final mesajlar = durum.mesajlar.reversed.toList();

    return Column(
      children: [
        Expanded(
          child: mesajlar.isEmpty
              ? EmptyState(
                  icon: MyosaIcons.sohbet,
                  message: l10n.chatEmpty(hastaAdi),
                )
              : ListView.builder(
                  reverse: true,
                  padding: const EdgeInsets.all(MyosaSpacing.md),
                  itemCount: mesajlar.length,
                  itemBuilder: (context, i) {
                    final m = mesajlar[i];
                    return Align(
                      alignment: m.myosaMi
                          ? Alignment.centerLeft
                          : Alignment.centerRight,
                      child: Container(
                        margin: const EdgeInsets.only(bottom: MyosaSpacing.sm),
                        padding: const EdgeInsets.all(MyosaSpacing.md),
                        constraints: const BoxConstraints(
                          maxWidth: MyosaSizes.formGenislikMax,
                        ),
                        decoration: BoxDecoration(
                          color: m.myosaMi
                              ? MyosaColors.yuzey
                              : MyosaColors.uyariSariZemin,
                          border: Border.all(color: MyosaColors.kenarlik),
                          borderRadius: BorderRadius.circular(MyosaRadius.md),
                        ),
                        child: Text(m.metin),
                      ),
                    );
                  },
                ),
        ),
        if (durum.bekliyor) const LinearProgressIndicator(),
        if (durum.hata)
          Padding(
            padding: const EdgeInsets.all(MyosaSpacing.sm),
            child: Row(
              children: [
                const Icon(MyosaIcons.uyari, color: MyosaColors.uyariTuruncu),
                const SizedBox(width: MyosaSpacing.sm),
                Expanded(child: Text(l10n.chatUnavailable)),
              ],
            ),
          ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.all(MyosaSpacing.sm),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _metin,
                    textInputAction: TextInputAction.send,
                    onSubmitted: (_) => _gonder(),
                    decoration: InputDecoration(hintText: l10n.chatHint),
                  ),
                ),
                const SizedBox(width: MyosaSpacing.sm),
                IconButton.filled(
                  tooltip: l10n.send,
                  onPressed: durum.bekliyor ? null : _gonder,
                  icon: const Icon(MyosaIcons.gonder),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
