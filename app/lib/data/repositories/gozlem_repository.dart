import 'package:supabase_flutter/supabase_flutter.dart';

import '../../domain/models/kayit.dart';
import '../../domain/models/konum.dart';

/// Konum, konuşma kayıtları ve raporlar: refakatçinin "ne oldu" sorusunun verisi.
class KonumRepository {
  KonumRepository(this._client);

  final SupabaseClient _client;

  /// En yeni önce.
  Stream<List<Konum>> izle(String hastaId, {int limit = 200}) => _client
      .from('konumlar')
      .stream(primaryKey: ['id'])
      .eq('hasta_id', hastaId)
      .order('zaman', ascending: false)
      .limit(limit)
      .map((rows) => rows.map(Konum.fromJson).toList());

  /// `bolge_ici` ve zamanı veritabanı tetikleyicisi doldurur.
  Future<void> ekle({
    required String hastaId,
    required double enlem,
    required double boylam,
    double? dogruluk,
  }) => _client.from('konumlar').insert({
    'hasta_id': hastaId,
    'enlem': enlem,
    'boylam': boylam,
    'dogruluk_m': dogruluk,
  });
}

class KayitRepository {
  KayitRepository(this._client);

  final SupabaseClient _client;

  Stream<List<Kayit>> izle(String hastaId, {int limit = 50}) => _client
      .from('kayitlar')
      .stream(primaryKey: ['id'])
      .eq('hasta_id', hastaId)
      .order('zaman', ascending: false)
      .limit(limit)
      .map((rows) => rows.map(Kayit.fromJson).toList());
}

class RaporRepository {
  RaporRepository(this._client);

  final SupabaseClient _client;

  Future<List<Rapor>> liste(String hastaId) async {
    final rows = await _client
        .from('raporlar')
        .select()
        .eq('hasta_id', hastaId)
        .order('olusturuldu', ascending: false)
        .limit(30);
    return rows.map(Rapor.fromJson).toList();
  }

  /// AI servisi yokken kural motorunun deterministik akşam raporunu üretir.
  Future<void> olustur(String hastaId) =>
      _client.rpc('rapor_olustur', params: {'p_hasta_id': hastaId});
}
