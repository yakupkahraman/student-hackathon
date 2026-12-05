import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../domain/models/bildirim.dart';
import '../l10n/app_localizations.dart';
import '../theme/myosa_icons.dart';
import '../theme/tokens.dart';

/// AsyncValue'yu yükleniyor / hata / veri olarak çizer.
class AsyncView<T> extends StatelessWidget {
  const AsyncView({super.key, required this.value, required this.builder});

  final AsyncValue<T> value;
  final Widget Function(T data) builder;

  @override
  Widget build(BuildContext context) {
    return value.when(
      data: builder,
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (error, _) => EmptyState(
        icon: MyosaIcons.uyari,
        message: AppLocalizations.of(context).genericError,
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.message});

  final IconData icon;
  final String message;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(MyosaSpacing.lg),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: MyosaSizes.ikonBuyuk, color: MyosaColors.ikincil),
            const SizedBox(height: MyosaSpacing.sm),
            Text(
              message,
              textAlign: TextAlign.center,
              style: const TextStyle(color: MyosaColors.ikincil),
            ),
          ],
        ),
      ),
    );
  }
}

/// Uyarı seviyesi: renk + ikon + metin birlikte (durum asla yalnızca renkle anlatılmaz, §10).
class SeviyeCipi extends StatelessWidget {
  const SeviyeCipi({super.key, required this.seviye});

  final UyariSeviyesi seviye;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final (zemin, yazi, ikon, etiket) = switch (seviye) {
      UyariSeviyesi.sari => (
        MyosaColors.uyariSariZemin,
        MyosaColors.uyariSariMetin,
        MyosaIcons.bilgi,
        l10n.levelYellow,
      ),
      UyariSeviyesi.turuncu => (
        MyosaColors.uyariTuruncu,
        MyosaColors.uyariUzeri,
        MyosaIcons.uyari,
        l10n.levelOrange,
      ),
      UyariSeviyesi.kirmizi => (
        MyosaColors.uyariKirmizi,
        MyosaColors.uyariUzeri,
        MyosaIcons.acil,
        l10n.levelRed,
      ),
    };
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: MyosaSpacing.sm,
        vertical: MyosaSpacing.xs,
      ),
      decoration: BoxDecoration(
        color: zemin,
        borderRadius: BorderRadius.circular(MyosaRadius.tam),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(ikon, size: MyosaSizes.ikonKucuk, color: yazi),
          const SizedBox(width: MyosaSpacing.xs),
          Text(
            etiket,
            style: TextStyle(
              color: yazi,
              fontSize: MyosaTextSize.kucuk,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}

class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(
        top: MyosaSpacing.lg,
        bottom: MyosaSpacing.sm,
      ),
      child: Text(
        text,
        style: Theme.of(context).textTheme.titleMedium
            ?.copyWith(fontWeight: FontWeight.w600),
      ),
    );
  }
}

/// Basit tarih/saat biçimleri.
abstract final class Bicim {
  static String saat(DateTime zaman) => DateFormat.Hm('tr').format(zaman);

  static String gunVeSaat(DateTime zaman) =>
      DateFormat('d MMM HH:mm', 'tr').format(zaman);

  static String gun(DateTime zaman) =>
      DateFormat('d MMMM EEEE', 'tr').format(zaman);

  static String uzunGun(DateTime zaman) =>
      DateFormat('d MMMM y, EEEE', 'tr').format(zaman);
}

/// Komut başarısız olduğunda tek tip geri bildirim.
void hataGoster(BuildContext context, [String? mesaj]) {
  ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(content: Text(mesaj ?? AppLocalizations.of(context).genericError)),
  );
}

void bilgiGoster(BuildContext context, String mesaj) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(mesaj)));
}
