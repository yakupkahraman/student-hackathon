import 'dart:ui' show Locale;

import 'package:battery_plus/battery_plus.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:http/http.dart' as http;
import 'package:speech_to_text/speech_to_text.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../config/constants.dart';
import '../config/env.dart';
import '../data/repositories/acil_repository.dart';
import '../data/repositories/auth_repository.dart';
import '../data/repositories/bakim_repository.dart';
import '../data/repositories/bildirim_repository.dart';
import '../data/repositories/demo_repository.dart';
import '../data/repositories/gozlem_repository.dart';
import '../data/repositories/hasta_repository.dart';
import '../data/repositories/sohbet_repository.dart';
import '../data/services/ai_api_client.dart';
import '../data/services/device_services.dart';
import '../data/services/local_notification_service.dart';
import '../data/services/location_service.dart';
import '../data/services/speech_service.dart';
import '../data/services/tts_service.dart';
import '../domain/use_cases/keyword_guard.dart';
import '../ui/core/l10n/app_localizations.dart';

// Bağımlılık enjeksiyonu: testlerde ve tasarım değişikliklerinde bu provider'lar override edilir.

// Servisler -----------------------------------------------------------------

final supabaseClientProvider = Provider<SupabaseClient>(
  (ref) => Supabase.instance.client,
);

final httpClientProvider = Provider<http.Client>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return client;
});

final aiApiClientProvider = Provider<AiApiClient>(
  (ref) => AiApiClient(
    baseUrl: Env.aiBaseUrl,
    httpClient: ref.watch(httpClientProvider),
    erisimTokeni: () => ref.read(authRepositoryProvider).erisimTokeni,
  ),
);

final speechServiceProvider = Provider<SpeechService>(
  (ref) => SpeechService(SpeechToText()),
);

final ttsServiceProvider = Provider<TtsService>(
  (ref) => TtsService(FlutterTts()),
);

final locationServiceProvider = Provider<LocationService>(
  (ref) => LocationService(),
);

final localNotificationServiceProvider = Provider<LocalNotificationService>(
  (ref) => LocalNotificationService(FlutterLocalNotificationsPlugin()),
);

final phoneServiceProvider = Provider<PhoneService>((ref) => PhoneService());

final batteryServiceProvider = Provider<BatteryService>(
  (ref) => BatteryService(Battery()),
);

/// ViewModel'lerin (BuildContext olmadan) seslendireceği metinler için.
final l10nProvider = Provider<AppLocalizations>(
  (ref) => lookupAppLocalizations(const Locale('tr')),
);

final keywordGuardProvider = Provider<KeywordGuard>(
  (ref) => KeywordGuard(acilIfadeler['tr']!),
);

// Repository'ler ----------------------------------------------------------------

final authRepositoryProvider = Provider<AuthRepository>(
  (ref) => AuthRepository(ref.watch(supabaseClientProvider)),
);

final hastaRepositoryProvider = Provider<HastaRepository>(
  (ref) => HastaRepository(ref.watch(supabaseClientProvider)),
);

final bildirimRepositoryProvider = Provider<BildirimRepository>(
  (ref) => BildirimRepository(ref.watch(supabaseClientProvider)),
);

final acilRepositoryProvider = Provider<AcilRepository>(
  (ref) => AcilRepository(ref.watch(supabaseClientProvider)),
);

final ilacRepositoryProvider = Provider<IlacRepository>(
  (ref) => IlacRepository(ref.watch(supabaseClientProvider)),
);

final takvimRepositoryProvider = Provider<TakvimRepository>(
  (ref) => TakvimRepository(ref.watch(supabaseClientProvider)),
);

final notRepositoryProvider = Provider<NotRepository>(
  (ref) => NotRepository(ref.watch(supabaseClientProvider)),
);

final mesajRepositoryProvider = Provider<MesajRepository>(
  (ref) => MesajRepository(ref.watch(supabaseClientProvider)),
);

final konumRepositoryProvider = Provider<KonumRepository>(
  (ref) => KonumRepository(ref.watch(supabaseClientProvider)),
);

final kayitRepositoryProvider = Provider<KayitRepository>(
  (ref) => KayitRepository(ref.watch(supabaseClientProvider)),
);

final raporRepositoryProvider = Provider<RaporRepository>(
  (ref) => RaporRepository(ref.watch(supabaseClientProvider)),
);

final sohbetRepositoryProvider = Provider<SohbetRepository>(
  (ref) => SohbetRepository(ref.watch(aiApiClientProvider)),
);

final demoRepositoryProvider = Provider<DemoRepository>(
  (ref) => DemoRepository(ref.watch(supabaseClientProvider)),
);
