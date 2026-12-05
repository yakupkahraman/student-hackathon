import '../../domain/models/profil.dart';
import '../../domain/models/sohbet.dart';
import '../services/ai_api_client.dart';

/// AI servisiyle konuşma; konuşma kimliğini sürdürür.
class SohbetRepository {
  SohbetRepository(this._ai);

  final AiApiClient _ai;
  final Map<KullaniciRolu, String> _konusmaIdleri = {};

  bool get kullanilabilir => _ai.yapilandirildi;

  Future<SohbetCevabi> gonder({
    required KullaniciRolu rol,
    required String metin,
    required DateTime zaman,
  }) async {
    final json = await _ai.chat(
      rol: rol.name,
      metin: metin,
      istemciZamani: zaman,
      konusmaId: _konusmaIdleri[rol],
    );
    final cevap = SohbetCevabi.fromJson(json);
    _konusmaIdleri[rol] = cevap.konusmaId;
    return cevap;
  }

  Future<void> servisiUyandir() => _ai.uyandir();

  void sifirla() => _konusmaIdleri.clear();
}
