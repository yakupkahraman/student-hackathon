import 'package:supabase_flutter/supabase_flutter.dart';

import '../../domain/models/profil.dart';

class AuthRepository {
  AuthRepository(this._client);

  final SupabaseClient _client;

  Stream<AuthState> get degisiklikler => _client.auth.onAuthStateChange;

  String? get kullaniciId => _client.auth.currentUser?.id;

  String? get erisimTokeni => _client.auth.currentSession?.accessToken;

  Future<void> girisYap({required String eposta, required String sifre}) =>
      _client.auth.signInWithPassword(email: eposta, password: sifre);

  Future<void> cikisYap() => _client.auth.signOut();

  /// Kayıt yalnızca refakatçi içindir; hasta hesabı refakatçinin davetiyle bağlanır (§9.3).
  /// Projede e-posta onayı açık olduğundan çoğunlukla oturum açılmaz ve `false` döner.
  /// Profil satırı burada değil, ilk girişte [profil] içinde kullanıcı bilgisinden yazılır:
  /// onaysız oturumda RLS profil eklemeye izin vermez.
  Future<bool> kayitOl({
    required String ad,
    required String telefon,
    required String eposta,
    required String sifre,
  }) async {
    final yanit = await _client.auth.signUp(
      email: eposta,
      password: sifre,
      data: {
        _adAnahtari: ad,
        _telefonAnahtari: telefon,
        _rolAnahtari: KullaniciRolu.refakatci.name,
      },
    );
    return yanit.session != null;
  }

  /// Hasta e-posta/şifre kullanmaz: cihaz anonim oturum açar, kod bu hesabı hastaya bağlar.
  /// Önceki denemede açılmış anonim oturum varsa yeniden kullanılır.
  Future<void> kodlaBaglan(String kod) async {
    if (_client.auth.currentUser == null) {
      await _client.auth.signInAnonymously();
    }
    try {
      await _client.rpc('hasta_davetini_kullan', params: {'p_kod': kod});
    } on PostgrestException catch (e) {
      if (e.code == _kodBulunamadi) throw GecersizKodHatasi();
      rethrow;
    }
  }

  Future<Profil?> profil(String userId) async {
    final row = await _client
        .from('profiller')
        .select()
        .eq('user_id', userId)
        .maybeSingle();
    if (row != null) return Profil.fromJson(row);
    return _kayittanProfilOlustur(userId);
  }

  Future<Profil?> _kayittanProfilOlustur(String userId) async {
    final kullanici = _client.auth.currentUser;
    if (kullanici == null || kullanici.id != userId) return null;
    final ad = kullanici.userMetadata?[_adAnahtari];
    final rol = kullanici.userMetadata?[_rolAnahtari];
    // Seed hesaplarında bu bilgi yok; onlar için profil yazılmaz.
    if (ad is! String || rol is! String) return null;

    final row = await _client
        .from('profiller')
        .insert({
          'user_id': userId,
          'rol': rol,
          'ad': ad,
          'telefon': kullanici.userMetadata?[_telefonAnahtari],
        })
        .select()
        .single();
    return Profil.fromJson(row);
  }

  /// hasta_davetini_kullan'ın "kod geçersiz ya da süresi dolmuş" hatası.
  static const _kodBulunamadi = 'P0002';
  static const _adAnahtari = 'ad';
  static const _rolAnahtari = 'rol';
  static const _telefonAnahtari = 'telefon';
}

/// Bağlantı kodu yok, kullanılmış ya da süresi dolmuş.
class GecersizKodHatasi implements Exception {}
