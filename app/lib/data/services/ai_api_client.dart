import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../../config/constants.dart';
import '../../utils/json.dart';

class AiApiException implements Exception {
  const AiApiException(this.mesaj);

  final String mesaj;

  @override
  String toString() => 'AiApiException: $mesaj';
}

/// AI servisinin `/chat` uç noktası (docs/ARCHITECTURE.md §5.1).
class AiApiClient {
  AiApiClient({
    required this._baseUrl,
    required http.Client httpClient,
    required this._erisimTokeni,
  }) : _http = httpClient;

  final String _baseUrl;
  final http.Client _http;
  final String? Function() _erisimTokeni;

  bool get yapilandirildi => _baseUrl.isNotEmpty;

  Future<Json> chat({
    required String rol,
    required String metin,
    required DateTime istemciZamani,
    String? konusmaId,
  }) async {
    if (!yapilandirildi) {
      throw const AiApiException('AI_BASE_URL tanımlı değil');
    }
    final token = _erisimTokeni();
    if (token == null) throw const AiApiException('Oturum yok');

    try {
      final cevap = await _http
          .post(
            Uri.parse('$_baseUrl/chat'),
            headers: {
              'Authorization': 'Bearer $token',
              'Content-Type': 'application/json',
            },
            body: jsonEncode({
              'rol': rol,
              'metin': metin,
              'istemci_zamani': _isoOffsetli(istemciZamani),
              'konusma_id': konusmaId,
            }),
          )
          .timeout(Sureler.aiZamanAsimi);
      if (cevap.statusCode != 200) {
        throw AiApiException('HTTP ${cevap.statusCode}');
      }
      return jsonDecode(utf8.decode(cevap.bodyBytes)) as Json;
    } on TimeoutException {
      throw const AiApiException('Zaman aşımı');
    } on http.ClientException catch (e) {
      throw AiApiException(e.message);
    }
  }

  /// Sözleşme "2026-12-05T10:45:00+03:00" biçimini bekliyor.
  /// Uyuyan sunucuyu ilk sohbetten önce uyandırır. Sonuç önemsizdir; hata yutulur.
  Future<void> uyandir() async {
    if (!yapilandirildi) return;
    try {
      await _http.get(Uri.parse(_baseUrl)).timeout(Sureler.aiUyandirma);
    } on Object {
      // Uyanmazsa ilk sohbet zaten kendi yedek cevabına düşer.
    }
  }

  static String _isoOffsetli(DateTime zaman) {
    final yerel = zaman.toLocal();
    final offset = yerel.timeZoneOffset;
    final isaret = offset.isNegative ? '-' : '+';
    final saat = offset.inHours.abs().toString().padLeft(2, '0');
    final dakika = (offset.inMinutes.abs() % 60).toString().padLeft(2, '0');
    final temel = yerel.toIso8601String().split('.').first;
    return '$temel$isaret$saat:$dakika';
  }
}
