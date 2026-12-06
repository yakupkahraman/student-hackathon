import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'config/env.dart';
import 'routing/router.dart';
import 'ui/core/l10n/app_localizations.dart';
import 'ui/core/theme/theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  Env.ensureConfigured();
  LicenseRegistry.addLicense(_fontLisanslari);
  await initializeDateFormatting('tr');
  await Supabase.initialize(
    url: Env.supabaseUrl,
    publishableKey: Env.supabasePublishableKey,
  );
  runApp(const ProviderScope(child: MyosaApp()));
}

/// OFL, gömülü fontla birlikte lisans metninin de dağıtılmasını ister.
Stream<LicenseEntry> _fontLisanslari() async* {
  for (final (aile, klasor) in [('Outfit', 'outfit'), ('Inter', 'inter')]) {
    final metin = await rootBundle.loadString('assets/fonts/$klasor/OFL.txt');
    yield LicenseEntryWithLineBreaks([aile], metin);
  }
}

class MyosaApp extends ConsumerWidget {
  const MyosaApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MaterialApp.router(
      onGenerateTitle: (context) => AppLocalizations.of(context).appTitle,
      debugShowCheckedModeBanner: false,
      theme: buildMyosaTheme(),
      routerConfig: ref.watch(routerProvider),
      locale: const Locale('tr'),
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        ...GlobalMaterialLocalizations.delegates,
      ],
    );
  }
}
