import 'package:material_ui/material_ui.dart';

import 'tokens.dart';

/// Görsel dil: kâğıt zemin, mürekkep metin, marka mavisi eylem, yumuşak köşe. Marka mavisi yalnızca logoda ve
/// hasta ekranının kendi tanımladığı yerlerde. Ekranlar yazı stilini burada adlandırılmış
/// rollerden alır (`Theme.of(context).textTheme.*`), kendi TextStyle'ını kurmaz.
ThemeData buildMyosaTheme() {
  const scheme = ColorScheme(
    brightness: Brightness.light,
    primary: MyosaColors.murekkep,
    onPrimary: MyosaColors.yuzey,
    secondary: MyosaColors.birincil,
    onSecondary: MyosaColors.birincilUzeri,
    error: MyosaColors.uyariKirmizi,
    onError: MyosaColors.uyariUzeri,
    surface: MyosaColors.yuzey,
    onSurface: MyosaColors.murekkep,
    onSurfaceVariant: MyosaColors.ikincil,
    outline: MyosaColors.kenarlik,
    surfaceContainerHighest: MyosaColors.kagit,
  );

  // Material 3'ün bileşene göre değişen yuvarlaklıkları yerine her yerde aynı köşe.
  const kose = RoundedRectangleBorder(
    borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.kose)),
  );
  const butonBoyu = Size(MyosaSizes.dokunmaMin, MyosaSizes.butonYukseklik);

  final base = ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    fontFamily: MyosaFonts.govde,
  );
  final metin = _metinRolleri(base.textTheme);

  return base.copyWith(
    scaffoldBackgroundColor: MyosaColors.kagit,
    textTheme: metin,
    appBarTheme: const AppBarTheme(
      backgroundColor: MyosaColors.kagit,
      foregroundColor: MyosaColors.murekkep,
      surfaceTintColor: MyosaColors.kagit,
      elevation: 0,
      scrolledUnderElevation: 0,
    ),
    // Seçili sekmeyi gösterge kutusu değil dolu ikon ve kalın etiket belli eder.
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: MyosaColors.kagit,
      surfaceTintColor: MyosaColors.kagit,
      elevation: 0,
      indicatorColor: Colors.transparent,
      overlayColor: const WidgetStatePropertyAll(Colors.transparent),
      iconTheme: WidgetStateProperty.resolveWith(
        (s) => IconThemeData(
          size: MyosaSizes.navIkon,
          color: s.contains(WidgetState.selected)
              ? MyosaColors.birincil
              : MyosaColors.ikincil,
        ),
      ),
      labelTextStyle: WidgetStateProperty.resolveWith(
        (s) => metin.bodyMedium?.copyWith(
          fontSize: MyosaTextSize.kucuk,
          fontWeight: s.contains(WidgetState.selected)
              ? FontWeight.w700
              : FontWeight.w500,
          color: s.contains(WidgetState.selected)
              ? MyosaColors.birincil
              : MyosaColors.ikincil,
        ),
      ),
    ),
    // Kartlar beyaz kutu değil, kâğıttan bir ton koyu pastel yüzey; kenar çizgisi yok.
    cardTheme: const CardThemeData(
      color: MyosaColors.kartKum,
      surfaceTintColor: MyosaColors.kartKum,
      elevation: 0,
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.kart)),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style:
          FilledButton.styleFrom(
            minimumSize: butonBoyu,
            padding: const EdgeInsets.symmetric(horizontal: MyosaSpacing.lg),
            textStyle: metin.labelLarge,
            shape: kose,
          ).copyWith(
            // Üzerine gelince ya da basılınca dolgu zemine döner, kenar kalır: buton "boşalır".
            backgroundColor: WidgetStateProperty.resolveWith(
              (s) => s.contains(WidgetState.disabled)
                  ? null
                  : _bosalir(s)
                  ? MyosaColors.kagit
                  : MyosaColors.birincil,
            ),
            foregroundColor: WidgetStateProperty.resolveWith(
              (s) => s.contains(WidgetState.disabled)
                  ? null
                  : _bosalir(s)
                  ? MyosaColors.birincil
                  : MyosaColors.birincilUzeri,
            ),
            side: WidgetStateProperty.resolveWith(
              (s) => s.contains(WidgetState.disabled)
                  ? null
                  : const BorderSide(
                      color: MyosaColors.birincil,
                      width: MyosaSizes.cizgiOdak,
                    ),
            ),
            overlayColor: const WidgetStatePropertyAll(Colors.transparent),
          ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: butonBoyu,
        padding: const EdgeInsets.symmetric(horizontal: MyosaSpacing.lg),
        textStyle: metin.labelLarge,
        foregroundColor: MyosaColors.murekkep,
        side: const BorderSide(color: MyosaColors.murekkep),
        shape: kose,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        textStyle: metin.labelLarge,
        foregroundColor: MyosaColors.murekkep,
        shape: kose,
      ),
    ),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: ButtonStyle(
        shape: const WidgetStatePropertyAll(kose),
        minimumSize: const WidgetStatePropertyAll(butonBoyu),
        textStyle: WidgetStatePropertyAll(metin.labelLarge),
        side: const WidgetStatePropertyAll(
          BorderSide(color: MyosaColors.murekkep),
        ),
        backgroundColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.selected)
              ? MyosaColors.birincil
              : MyosaColors.yuzey,
        ),
        foregroundColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.selected)
              ? MyosaColors.birincilUzeri
              : MyosaColors.murekkep,
        ),
      ),
    ),
    iconButtonTheme: IconButtonThemeData(
      style: IconButton.styleFrom(shape: kose),
    ),
    floatingActionButtonTheme: const FloatingActionButtonThemeData(shape: kose),
    // Kutu yerine alt çizgi: zemine bir kutu daha eklemez, form sade kalır.
    // Etiket hep alanın üstünde durur; alan boşken de ne yazılacağı görünür.
    inputDecorationTheme: InputDecorationTheme(
      filled: false,
      floatingLabelBehavior: FloatingLabelBehavior.always,
      contentPadding: const EdgeInsets.symmetric(vertical: MyosaSpacing.md),
      labelStyle: metin.bodyMedium?.copyWith(
        color: MyosaColors.ikincil,
        fontWeight: FontWeight.w500,
      ),
      // Flutter üste kalkan etiketi %75'e küçültür; görünen boyut gövde metni olsun diye büyütülür.
      floatingLabelStyle: metin.bodyMedium?.copyWith(
        color: MyosaColors.ikincil,
        fontWeight: FontWeight.w500,
        fontSize: MyosaTextSize.govde / 0.75,
      ),
      helperStyle: metin.bodyMedium?.copyWith(color: MyosaColors.ikincil),
      // Çizgi, kâğıt zeminde en az 3:1 olmalı (WCAG 1.4.11); kenarlık token'ı 1,4:1 kalıyor.
      border: const UnderlineInputBorder(
        borderSide: BorderSide(color: MyosaColors.ikincil),
      ),
      enabledBorder: const UnderlineInputBorder(
        borderSide: BorderSide(color: MyosaColors.ikincil),
      ),
      focusedBorder: const UnderlineInputBorder(
        borderSide: BorderSide(
          color: MyosaColors.murekkep,
          width: MyosaSizes.cizgiOdak,
        ),
      ),
      errorBorder: const UnderlineInputBorder(
        borderSide: BorderSide(color: MyosaColors.uyariKirmizi),
      ),
      focusedErrorBorder: const UnderlineInputBorder(
        borderSide: BorderSide(
          color: MyosaColors.uyariKirmizi,
          width: MyosaSizes.cizgiOdak,
        ),
      ),
    ),
    // Alttan açılan sayfa yalnızca üst köşelerinden yuvarlak; ekranın altına oturur.
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: MyosaColors.kagit,
      surfaceTintColor: MyosaColors.kagit,
      showDragHandle: true,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(MyosaRadius.kart),
        ),
      ),
    ),
    dialogTheme: const DialogThemeData(shape: kose),
    datePickerTheme: const DatePickerThemeData(shape: kose),
    timePickerTheme: const TimePickerThemeData(shape: kose),
    snackBarTheme: const SnackBarThemeData(shape: kose),
    dividerTheme: const DividerThemeData(color: MyosaColors.kenarlik),
  );
}

/// Adlandırılmış yazı rolleri. Büyük başlıklar sıkı harf aralıklı, gövde metni rahat satır aralıklı.
TextTheme _metinRolleri(TextTheme t) {
  TextStyle? baslik(TextStyle? s) => s?.copyWith(fontFamily: MyosaFonts.baslik);

  return t
      .copyWith(
        displayLarge: baslik(t.displayLarge),
        displayMedium: baslik(t.displayMedium)?.copyWith(
          fontSize: MyosaTextSize.karsilamaBaslik,
          fontWeight: FontWeight.w600,
          letterSpacing: MyosaTextSize.karsilamaBaslik * _sikiAralik,
          height: 1.05,
        ),
        displaySmall: baslik(t.displaySmall),
        headlineLarge: baslik(t.headlineLarge),
        headlineMedium: baslik(t.headlineMedium)?.copyWith(
          fontSize: MyosaTextSize.ekranBaslik,
          fontWeight: FontWeight.w600,
          letterSpacing: MyosaTextSize.ekranBaslik * _sikiAralik,
          height: 1.15,
        ),
        headlineSmall: baslik(t.headlineSmall),
        titleLarge: baslik(
          t.titleLarge,
        )?.copyWith(fontSize: MyosaTextSize.marka, fontWeight: FontWeight.w600),
        titleMedium: baslik(t.titleMedium),
        titleSmall: baslik(t.titleSmall),
        bodyLarge: t.bodyLarge?.copyWith(
          fontSize: MyosaTextSize.ekranAlt,
          height: 1.45,
        ),
        bodyMedium: t.bodyMedium?.copyWith(
          fontSize: MyosaTextSize.govde,
          height: 1.45,
        ),
        labelLarge: baslik(
          t.labelLarge,
        )?.copyWith(fontSize: MyosaTextSize.buton, fontWeight: FontWeight.w600),
      )
      .apply(
        bodyColor: MyosaColors.murekkep,
        displayColor: MyosaColors.murekkep,
      );
}

bool _bosalir(Set<WidgetState> s) =>
    s.contains(WidgetState.hovered) || s.contains(WidgetState.pressed);

/// Flutter harf aralığını piksel ister; boyuta oranla verilir (≈ -0.02em).
const _sikiAralik = -0.02;
