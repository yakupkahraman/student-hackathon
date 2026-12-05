import 'package:battery_plus/battery_plus.dart';
import 'package:url_launcher/url_launcher.dart';

class PhoneService {
  /// Numara tuşlanmış olarak açılır; aramayı kullanıcı başlatır (Android acil numarayı kendisi arayamaz).
  Future<bool> ara(String numara) =>
      launchUrl(Uri(scheme: 'tel', path: numara.replaceAll(' ', '')));
}

class BatteryService {
  BatteryService(this._battery);

  final Battery _battery;

  Future<int?> seviye() async {
    try {
      return await _battery.batteryLevel;
    } on Exception {
      return null;
    }
  }
}
