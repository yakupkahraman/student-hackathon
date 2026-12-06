import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:timezone/data/latest.dart' as tz_data;
import 'package:timezone/timezone.dart' as tz;

import '../../domain/models/gun_saati.dart';

enum BildirimKanali {
  hatirlatma('hatirlatmalar', 'Hatırlatmalar', Importance.high),
  uyari('uyarilar', 'Uyarılar', Importance.high),
  acil('acil', 'Acil durumlar', Importance.max);

  const BildirimKanali(this.id, this.ad, this.onem);
  final String id;
  final String ad;
  final Importance onem;
}

/// Yerel bildirimler. FCM yok: uyarılar Realtime ile gelir, burada gösterilir.
class LocalNotificationService {
  LocalNotificationService(this._plugin);

  final FlutterLocalNotificationsPlugin _plugin;
  bool _hazir = false;

  Future<void> hazirla({String saatDilimi = 'Europe/Istanbul'}) async {
    if (_hazir) return;
    tz_data.initializeTimeZones();
    tz.setLocalLocation(tz.getLocation(saatDilimi));
    await _plugin.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@drawable/ic_stat_myosa'),
        // İzin açılışta değil, izinIste() ile rol seçildikten sonra istenir.
        iOS: DarwinInitializationSettings(
          requestAlertPermission: false,
          requestBadgePermission: false,
          requestSoundPermission: false,
        ),
      ),
    );
    _hazir = true;
  }

  Future<bool> izinIste() async {
    final ios = _plugin
        .resolvePlatformSpecificImplementation<
          IOSFlutterLocalNotificationsPlugin
        >();
    if (ios != null) {
      return await ios.requestPermissions(
            alert: true,
            badge: true,
            sound: true,
          ) ??
          false;
    }
    final android = _plugin
        .resolvePlatformSpecificImplementation<
          AndroidFlutterLocalNotificationsPlugin
        >();
    return await android?.requestNotificationsPermission() ?? true;
  }

  NotificationDetails _detay(BildirimKanali kanal) => NotificationDetails(
    android: AndroidNotificationDetails(
      kanal.id,
      kanal.ad,
      importance: kanal.onem,
      priority: kanal == BildirimKanali.acil ? Priority.max : Priority.high,
      category: kanal == BildirimKanali.acil
          ? AndroidNotificationCategory.alarm
          : AndroidNotificationCategory.reminder,
    ),
  );

  Future<void> goster({
    required int id,
    required String baslik,
    required String metin,
    BildirimKanali kanal = BildirimKanali.uyari,
  }) async {
    await hazirla();
    await _plugin.show(
      id: id,
      title: baslik,
      body: metin,
      notificationDetails: _detay(kanal),
    );
  }

  /// Her gün aynı saatte (ilaç saatleri).
  Future<void> gunlukPlanla({
    required int id,
    required GunSaati saat,
    required String baslik,
    required String metin,
  }) async {
    await hazirla();
    final simdi = tz.TZDateTime.now(tz.local);
    var zaman = tz.TZDateTime(
      tz.local,
      simdi.year,
      simdi.month,
      simdi.day,
      saat.saat,
      saat.dakika,
    );
    if (!zaman.isAfter(simdi)) zaman = zaman.add(const Duration(days: 1));
    await _plugin.zonedSchedule(
      id: id,
      scheduledDate: zaman,
      notificationDetails: _detay(BildirimKanali.hatirlatma),
      // Kesin alarm izni (SCHEDULE_EXACT_ALARM) istememek için; birkaç dakikalık kayma kabul.
      androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
      title: baslik,
      body: metin,
      matchDateTimeComponents: DateTimeComponents.time,
    );
  }

  Future<void> birKezPlanla({
    required int id,
    required DateTime zaman,
    required String baslik,
    required String metin,
  }) async {
    await hazirla();
    final hedef = tz.TZDateTime.from(zaman, tz.local);
    if (!hedef.isAfter(tz.TZDateTime.now(tz.local))) return;
    await _plugin.zonedSchedule(
      id: id,
      scheduledDate: hedef,
      notificationDetails: _detay(BildirimKanali.hatirlatma),
      androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
      title: baslik,
      body: metin,
    );
  }

  Future<void> planlilariTemizle() async {
    await hazirla();
    await _plugin.cancelAllPendingNotifications();
  }
}
