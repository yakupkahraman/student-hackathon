import 'package:material_ui/material_ui.dart';

import 'tokens.dart';

ThemeData buildMyosaTheme() {
  const scheme = ColorScheme(
    brightness: Brightness.light,
    primary: MyosaColors.birincil,
    onPrimary: MyosaColors.birincilUzeri,
    secondary: MyosaColors.ikincil,
    onSecondary: MyosaColors.yuzey,
    error: MyosaColors.uyariKirmizi,
    onError: MyosaColors.uyariUzeri,
    surface: MyosaColors.yuzey,
    onSurface: MyosaColors.murekkep,
    onSurfaceVariant: MyosaColors.ikincil,
    outline: MyosaColors.kenarlik,
    surfaceContainerHighest: MyosaColors.kagit,
  );

  final base = ThemeData(colorScheme: scheme, useMaterial3: true);

  return base.copyWith(
    scaffoldBackgroundColor: MyosaColors.kagit,
    textTheme: base.textTheme.apply(
      bodyColor: MyosaColors.murekkep,
      displayColor: MyosaColors.murekkep,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: MyosaColors.kagit,
      foregroundColor: MyosaColors.murekkep,
      surfaceTintColor: MyosaColors.kagit,
      elevation: 0,
    ),
    navigationBarTheme: const NavigationBarThemeData(
      backgroundColor: MyosaColors.yuzey,
      indicatorColor: MyosaColors.uyariSariZemin,
      surfaceTintColor: MyosaColors.yuzey,
    ),
    cardTheme: const CardThemeData(
      color: MyosaColors.yuzey,
      surfaceTintColor: MyosaColors.yuzey,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        side: BorderSide(color: MyosaColors.kenarlik),
        borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.md)),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(MyosaSizes.dokunmaMin, MyosaSizes.dokunmaMin),
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.sm)),
        ),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(MyosaSizes.dokunmaMin, MyosaSizes.dokunmaMin),
        side: const BorderSide(color: MyosaColors.kenarlik),
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.sm)),
        ),
      ),
    ),
    inputDecorationTheme: const InputDecorationTheme(
      filled: true,
      fillColor: MyosaColors.yuzey,
      border: OutlineInputBorder(
        borderSide: BorderSide(color: MyosaColors.kenarlik),
        borderRadius: BorderRadius.all(Radius.circular(MyosaRadius.sm)),
      ),
    ),
    dividerTheme: const DividerThemeData(color: MyosaColors.kenarlik),
  );
}
