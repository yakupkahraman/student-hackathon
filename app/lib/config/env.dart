/// Derleme zamanında `--dart-define-from-file=dart_defines.json` ile verilir; repo'da değer tutulmaz.
abstract final class Env {
  static const supabaseUrl = String.fromEnvironment('SUPABASE_URL');
  static const supabasePublishableKey = String.fromEnvironment(
    'SUPABASE_PUBLISHABLE_KEY',
  );
  static const aiBaseUrl = String.fromEnvironment('AI_BASE_URL');

  /// Demoda konum panelden simüle edilir; gerçek GPS bunu ezmesin diye varsayılan kapalı.
  static const gercekKonumTakibi = bool.fromEnvironment('KONUM_TAKIBI');

  static void ensureConfigured() {
    final missing = [
      if (supabaseUrl.isEmpty) 'SUPABASE_URL',
      if (supabasePublishableKey.isEmpty) 'SUPABASE_PUBLISHABLE_KEY',
    ];
    if (missing.isNotEmpty) {
      throw StateError(
        'Eksik --dart-define değerleri: ${missing.join(', ')}. '
        'README.md içindeki çalıştırma komutuna bakın.',
      );
    }
  }
}
