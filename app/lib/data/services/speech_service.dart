import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// Cihazda konuşma tanıma. Ham ses cihazdan çıkmaz; yalnızca metin döner (§0.6).
class SpeechService {
  SpeechService(this._stt);

  final SpeechToText _stt;
  void Function()? _bittiDinleyici;

  bool get dinliyor => _stt.isListening;

  Future<bool> hazirla() => _stt.initialize(
    onStatus: (durum) {
      if (durum == SpeechToText.doneStatus ||
          durum == SpeechToText.notListeningStatus) {
        _bittiDinleyici?.call();
      }
    },
    onError: (_) => _bittiDinleyici?.call(),
  );

  /// [onSonuc] her ara sonuçta çağrılır; `son` true ise cümle bitmiştir.
  /// [onBitti] tanıma sonuç üretmeden bittiğinde de çağrılır.
  Future<void> dinle({
    required void Function(String metin, bool son) onSonuc,
    required void Function() onBitti,
    String localeId = 'tr_TR',
  }) async {
    _bittiDinleyici = onBitti;
    await _stt.listen(
      onResult: (SpeechRecognitionResult r) =>
          onSonuc(r.recognizedWords, r.finalResult),
      listenOptions: SpeechListenOptions(
        localeId: localeId,
        listenFor: const Duration(seconds: 30),
        pauseFor: const Duration(seconds: 3),
        partialResults: true,
        cancelOnError: true,
      ),
    );
  }

  Future<void> durdur() => _stt.stop();
}
