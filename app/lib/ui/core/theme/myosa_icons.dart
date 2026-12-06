import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';
import 'package:reicon_flutter/reicon_flutter.dart';

/// Reicon'daki bir ikonun adı. Sabit olabilsin diye path verisi değil ad tutulur.
@immutable
class MyosaIkonVerisi {
  const MyosaIkonVerisi(this.ad);

  final String ad;
}

/// Uygulamadaki tüm ikonlar (Reicon, Outline: 24 ızgara, 1,5 px çizgi). Aynı anlam her
/// ekranda aynı ikonla gösterilsin diye tek yerde. Outline setinde dolu çizilenler
/// (warning, note, document…) bilerek seçilmedi; hepsi aynı çizgi dilinde kalsın.
abstract final class MyosaIcons {
  static const konus = MyosaIkonVerisi('microphone');
  static const dinliyor = MyosaIkonVerisi('soundwave');
  static const ara = MyosaIkonVerisi('call');
  static const acil = MyosaIkonVerisi('siren');
  static const cikis = MyosaIkonVerisi('logout');
  static const uyari = MyosaIkonVerisi('alertTriangle');
  static const bilgi = MyosaIkonVerisi('infoCircle');
  static const tamam = MyosaIkonVerisi('checkCircle');
  static const iyi = MyosaIkonVerisi('smileCircle');
  static const yardim = MyosaIkonVerisi('hand');
  static const konum = MyosaIkonVerisi('location');
  static const ev = MyosaIkonVerisi('home2');
  static const ilac = MyosaIkonVerisi('pill');
  static const mesaj = MyosaIkonVerisi('chatRoundLine');
  static const sohbet = MyosaIkonVerisi('messageDots');
  static const takvim = MyosaIkonVerisi('calendar2');
  static const pil = MyosaIkonVerisi('battery');
  static const sinyal = MyosaIkonVerisi('signalStream');
  static const durum = MyosaIkonVerisi('widget');
  static const uyarilar = MyosaIkonVerisi('bell');
  static const harita = MyosaIkonVerisi('map');
  static const dahaFazla = MyosaIkonVerisi('moreH');
  static const zamanCizelgesi = MyosaIkonVerisi('history');
  static const not = MyosaIkonVerisi('notes');
  static const rapor = MyosaIkonVerisi('fileText');
  static const demo = MyosaIkonVerisi('flask');
  static const ekle = MyosaIkonVerisi('add');
  static const sil = MyosaIkonVerisi('trash2');
  static const gonder = MyosaIkonVerisi('send');
  static const ustlen = MyosaIkonVerisi('userCheck');
  static const dogru = MyosaIkonVerisi('like');
  static const normal = MyosaIkonVerisi('dislike');
  static const saat = MyosaIkonVerisi('clock');
  static const sifirla = MyosaIkonVerisi('refresh');
  static const ileri = MyosaIkonVerisi('chevronRight');
  static const devam = MyosaIkonVerisi('arrowRight');
  static const klavye = MyosaIkonVerisi('keyboard');
  static const kapat = MyosaIkonVerisi('x');
  static const refakatci = MyosaIkonVerisi('users');
  static const kendim = MyosaIkonVerisi('user');
  static const kayit = MyosaIkonVerisi('clipboardText');
  static const kural = MyosaIkonVerisi('checklist');
  static const ai = MyosaIkonVerisi('sparkles');
}

/// [Icon] yerine: renk ve boyutu [IconTheme]'den alır, böylece butonların içinde
/// ön plan rengine (basılıyken tersine dönen renk dahil) kendiliğinden uyar.
class MyosaIkon extends StatelessWidget {
  const MyosaIkon(
    this.ikon, {
    super.key,
    this.size,
    this.color,
    this.semanticLabel,
    this.dolu = false,
  });

  final MyosaIkonVerisi ikon;
  final double? size;
  final Color? color;
  final String? semanticLabel;

  /// Seçili sekme gibi tek bir "etkin" durumu göstermek için dolu çizim.
  final bool dolu;

  @override
  Widget build(BuildContext context) {
    final tema = IconTheme.of(context);
    final boyut = size ?? tema.size ?? 24;
    var renk = color ?? tema.color ?? DefaultTextStyle.of(context).style.color;
    if (renk != null && tema.opacity != null && tema.opacity! < 1) {
      renk = renk.withValues(alpha: renk.a * tema.opacity!);
    }
    final path = (dolu ? Reicon.filled : Reicon.outline)[ikon.ad];
    assert(path != null, 'Reicon ikonu yok: ${ikon.ad}');
    final resim = SvgPicture.string(
      reiconSvg(path ?? ''),
      width: boyut,
      height: boyut,
      colorFilter: renk == null
          ? null
          : ColorFilter.mode(renk, BlendMode.srcIn),
    );
    return semanticLabel == null
        ? ExcludeSemantics(child: resim)
        : Semantics(label: semanticLabel, image: true, child: resim);
  }
}
