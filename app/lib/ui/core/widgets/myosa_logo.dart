import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../../config/constants.dart';
import '../theme/tokens.dart';

/// Myosa işareti: beş çizgi yapraklı unutmabeni ve ortada sarı göz.
///
/// Logo dosyaları repoda olmadığından docs/logo-guide.html'deki yapı ölçülerinden çizilir.
/// Ölçüler kılavuzun 256 birimlik karesindedir; boyuta göre ölçeklenir.
///
/// [acilsin] verilirse yapraklar merkezde iç içe başlar ve dışa doğru açılır.
/// Sistemde "hareketi azalt" açıksa animasyon atlanır, çiçek açık hâliyle çizilir.
class MyosaIsaret extends StatefulWidget {
  const MyosaIsaret({
    super.key,
    required this.boyut,
    this.etiket,
    this.acilsin = false,
  });

  final double boyut;

  /// Ekran okuyucu için; verilmezse işaret süs sayılır.
  final String? etiket;

  final bool acilsin;

  @override
  State<MyosaIsaret> createState() => _MyosaIsaretState();
}

class _MyosaIsaretState extends State<MyosaIsaret>
    with SingleTickerProviderStateMixin {
  late final _kontrol = AnimationController(
    vsync: this,
    duration: Sureler.logoAcilis,
    value: widget.acilsin ? 0 : 1,
  );
  late final _acilma = CurvedAnimation(
    parent: _kontrol,
    curve: Curves.easeOutCubic,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!widget.acilsin || _kontrol.isAnimating || _kontrol.isCompleted) return;
    if (MediaQuery.disableAnimationsOf(context)) {
      _kontrol.value = 1;
    } else {
      _kontrol.forward();
    }
  }

  @override
  void dispose() {
    _acilma.dispose();
    _kontrol.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final cizim = RepaintBoundary(
      child: CustomPaint(
        size: Size.square(widget.boyut),
        painter: _IsaretCizeri(_acilma),
      ),
    );
    if (widget.etiket == null) return ExcludeSemantics(child: cizim);
    return Semantics(label: widget.etiket, image: true, child: cizim);
  }
}

class _IsaretCizeri extends CustomPainter {
  _IsaretCizeri(this.acilma) : super(repaint: acilma);

  /// 0: yapraklar merkezde iç içe, 1: kılavuzdaki açık hâl.
  final Animation<double> acilma;

  static const _kare = 256.0;
  static const _merkez = Offset(128, 133.68);
  static const _yaprakUzaklik = 70.0;
  static const _yaprakYaricap = 40.0;
  static const _cizgi = 16.0;
  static const _gozYaricap = 19.0;

  // Her yay, yaprağın yönüne göre aynı açıdan başlar ve aynı açıyı tarar.
  // Uçlar r 38 halkasının dışında ve komşu çizginin 12 birim önünde kalır (kılavuz §2).
  static const _yayBaslangic = 82.5 * math.pi / 180;
  static const _yayTarama = -237 * math.pi / 180;

  // Açılırken yapraklar bir yaprak aralığının yarısı kadar dönerek yerine oturur; tomurcuk gibi.
  static const _acilmaDonusu = -math.pi / 5;

  @override
  void paint(Canvas canvas, Size size) {
    final t = acilma.value;
    canvas.scale(size.width / _kare);

    final yaprak = Paint()
      ..color = MyosaColors.markaMavi
      ..style = PaintingStyle.stroke
      ..strokeWidth = _cizgi
      ..strokeCap = StrokeCap.round;

    final donus = _acilmaDonusu * (1 - t);
    for (var i = 0; i < 5; i++) {
      final yon = -math.pi / 2 + i * 2 * math.pi / 5 + donus;
      final yaprakMerkezi =
          _merkez + Offset(math.cos(yon), math.sin(yon)) * _yaprakUzaklik * t;
      canvas.drawArc(
        Rect.fromCircle(center: yaprakMerkezi, radius: _yaprakYaricap),
        yon + _yayBaslangic,
        _yayTarama,
        false,
        yaprak,
      );
    }

    // Göz yaprakların üstünde; açılış boyunca hafifçe büyüyerek yerine oturur.
    canvas.drawCircle(
      _merkez,
      _gozYaricap * (0.6 + 0.4 * t),
      Paint()..color = MyosaColors.vurgu,
    );
  }

  @override
  bool shouldRepaint(_IsaretCizeri oldDelegate) => oldDelegate.acilma != acilma;
}
