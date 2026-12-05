import 'package:geolocator/geolocator.dart';

typedef KonumOlcumu = ({double enlem, double boylam, double dogruluk});

class LocationService {
  Future<bool> izinVarMi() async {
    var izin = await Geolocator.checkPermission();
    if (izin == LocationPermission.denied) {
      izin = await Geolocator.requestPermission();
    }
    return izin == LocationPermission.always ||
        izin == LocationPermission.whileInUse;
  }

  Future<KonumOlcumu?> mevcutKonum() async {
    if (!await Geolocator.isLocationServiceEnabled()) return null;
    if (!await izinVarMi()) return null;
    final p = await Geolocator.getCurrentPosition(
      locationSettings: const LocationSettings(accuracy: LocationAccuracy.high),
    );
    return (enlem: p.latitude, boylam: p.longitude, dogruluk: p.accuracy);
  }
}
