import 'package:flutter_tts/flutter_tts.dart';

/// Cihazda metin okuma (`tr-TR`).
class TtsService {
  TtsService(this._tts);

  final FlutterTts _tts;
  bool _hazir = false;

  Future<void> _hazirla() async {
    if (_hazir) return;
    await _tts.setLanguage('tr-TR');
    // Hastaya yavaş ve sakin konuşulur.
    await _tts.setSpeechRate(0.42);
    await _tts.awaitSpeakCompletion(true);
    _hazir = true;
  }

  Future<void> konus(String metin) async {
    if (metin.trim().isEmpty) return;
    await _hazirla();
    await _tts.stop();
    await _tts.speak(metin);
  }

  Future<void> sus() => _tts.stop();
}
