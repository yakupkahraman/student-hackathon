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

  Future<Profil?> profil(String userId) async {
    final row = await _client
        .from('profiller')
        .select()
        .eq('user_id', userId)
        .maybeSingle();
    return row == null ? null : Profil.fromJson(row);
  }
}
