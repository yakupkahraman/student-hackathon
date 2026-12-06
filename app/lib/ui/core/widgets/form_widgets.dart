import 'package:material_ui/material_ui.dart';

import '../theme/myosa_icons.dart';
import '../theme/tokens.dart';

/// Form ekranlarının ortak düzeni (giriş, kayıt, hasta ekleme): üstte başlık, ortada form, altta hesap bağlantısı.
class AuthIskeleti extends StatelessWidget {
  const AuthIskeleti({
    super.key,
    required this.baslik,
    required this.altBaslik,
    required this.children,
    this.alt,
  });

  final String baslik;
  final String altBaslik;
  final List<Widget> children;
  final Widget? alt;

  @override
  Widget build(BuildContext context) {
    final metin = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(),
      body: SafeArea(
        top: false,
        child: Column(
          children: [
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(
                  MyosaSpacing.lg,
                  MyosaSpacing.sm,
                  MyosaSpacing.lg,
                  MyosaSpacing.lg,
                ),
                child: Align(
                  alignment: Alignment.topCenter,
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(
                      maxWidth: MyosaSizes.formGenislikMax,
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Semantics(
                          header: true,
                          child: Text(baslik, style: metin.headlineMedium),
                        ),
                        const SizedBox(height: MyosaSpacing.sm),
                        Text(
                          altBaslik,
                          style: metin.bodyLarge?.copyWith(
                            color: MyosaColors.ikincil,
                          ),
                        ),
                        const SizedBox(height: MyosaSpacing.xl),
                        ...children,
                      ],
                    ),
                  ),
                ),
              ),
            ),
            if (alt != null)
              Padding(
                padding: const EdgeInsets.only(bottom: MyosaSpacing.sm),
                child: alt,
              ),
          ],
        ),
      ),
    );
  }
}

/// "Hesabınız var mı? Giriş yap" satırı. Soru ve bağlantı tek cümle gibi okunsun diye
/// aynı boyutta; bağlantı kalın ve altı çizili, böylece rengi olmadan da tıklanabilir görünür.
class HesapBaglantisi extends StatelessWidget {
  const HesapBaglantisi({
    super.key,
    required this.soru,
    required this.eylem,
    required this.onPressed,
  });

  final String soru;
  final String eylem;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final yazi = Theme.of(context).textTheme.bodyMedium;

    return Wrap(
      alignment: WrapAlignment.center,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Text(soru, style: yazi?.copyWith(color: MyosaColors.ikincil)),
        TextButton(
          onPressed: onPressed,
          style: TextButton.styleFrom(
            textStyle: yazi?.copyWith(
              fontWeight: FontWeight.w600,
              decoration: TextDecoration.underline,
            ),
          ),
          child: Text(eylem),
        ),
      ],
    );
  }
}

/// Tam genişlik ana buton: etiket ortada, ok sağda.
class AnaButon extends StatelessWidget {
  const AnaButon({
    super.key,
    required this.etiket,
    required this.onPressed,
    this.yukleniyor = false,
  });

  final String etiket;
  final VoidCallback onPressed;
  final bool yukleniyor;

  @override
  Widget build(BuildContext context) {
    return FilledButton(
      onPressed: yukleniyor ? null : onPressed,
      // Etiket ortada, ok sağda; ok etiketi kaydırmasın diye üst üste dizilir.
      child: Stack(
        alignment: Alignment.center,
        children: [
          Text(etiket),
          Align(
            alignment: AlignmentDirectional.centerEnd,
            child: yukleniyor
                ? const SizedBox.square(
                    dimension: MyosaSizes.ikon,
                    child: CircularProgressIndicator(),
                  )
                : const MyosaIkon(MyosaIcons.devam),
          ),
        ],
      ),
    );
  }
}

/// Form hatası: ikon ve metin birlikte (durum yalnızca renkle anlatılmaz).
/// Canlı bölge: hata belirince ekran okuyucu kendiliğinden okur.
class FormMesaji extends StatelessWidget {
  const FormMesaji({super.key, required this.metin});

  final String metin;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      child: Padding(
        padding: const EdgeInsets.only(bottom: MyosaSpacing.md),
        child: Row(
          children: [
            const MyosaIkon(MyosaIcons.uyari, color: MyosaColors.uyariKirmizi),
            const SizedBox(width: MyosaSpacing.sm),
            Expanded(
              child: Text(metin, style: Theme.of(context).textTheme.bodyMedium),
            ),
          ],
        ),
      ),
    );
  }
}

/// Auth formlarındaki metin alanlarının yazı boyutu; iOS'ta 16'nın altı sayfayı yakınlaştırır.
const authGirdiYazisi = TextStyle(fontSize: MyosaTextSize.girdi);
