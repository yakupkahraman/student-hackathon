import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../di/session.dart';
import '../domain/models/profil.dart';
import '../ui/features/auth/views/login_screen.dart';
import '../ui/features/caregiver/views/alerts_screen.dart';
import '../ui/features/caregiver/views/care_screens.dart';
import '../ui/features/caregiver/views/caregiver_shell.dart';
import '../ui/features/caregiver/views/demo_screen.dart';
import '../ui/features/patient/views/patient_home_screen.dart';
import 'routes.dart';

/// Rol tabanlı yönlendirme: profil yüklenene kadar splash, sonra role göre ana ekran.
String? yonlendir(AsyncValue<Profil?> profil, String konum) {
  if (!profil.hasValue) {
    if (profil.hasError) return konum == Routes.giris ? null : Routes.giris;
    return konum == Routes.splash ? null : Routes.splash;
  }
  final p = profil.value;
  if (p == null) return konum == Routes.giris ? null : Routes.giris;

  final ana = p.rol == KullaniciRolu.hasta ? Routes.hasta : Routes.refakatci;
  if (!konum.startsWith(ana)) return ana;
  return null;
}

final routerProvider = Provider<GoRouter>((ref) {
  final yenile = ValueNotifier(0);
  ref
    ..listen(profilProvider, (_, _) => yenile.value++)
    ..onDispose(yenile.dispose);

  return GoRouter(
    initialLocation: Routes.splash,
    refreshListenable: yenile,
    redirect: (context, state) =>
        yonlendir(ref.read(profilProvider), state.matchedLocation),
    routes: [
      GoRoute(path: Routes.splash, builder: (_, _) => const SplashScreen()),
      GoRoute(path: Routes.giris, builder: (_, _) => const LoginScreen()),
      GoRoute(path: Routes.hasta, builder: (_, _) => const PatientHomeScreen()),
      GoRoute(
        path: Routes.refakatci,
        builder: (_, _) => const CaregiverShell(),
        routes: [
          GoRoute(
            path: 'uyari/:id',
            builder: (_, state) =>
                AlertDetailScreen(id: state.pathParameters['id']!),
          ),
          GoRoute(path: 'zaman', builder: (_, _) => const TimelineScreen()),
          GoRoute(path: 'takvim', builder: (_, _) => const CalendarScreen()),
          GoRoute(path: 'ilac', builder: (_, _) => const MedicationScreen()),
          GoRoute(path: 'notlar', builder: (_, _) => const NotesScreen()),
          GoRoute(path: 'mesajlar', builder: (_, _) => const MessagesScreen()),
          GoRoute(path: 'raporlar', builder: (_, _) => const ReportsScreen()),
          GoRoute(path: 'demo', builder: (_, _) => const DemoScreen()),
        ],
      ),
    ],
  );
});
