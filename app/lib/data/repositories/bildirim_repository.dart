import 'package:supabase_flutter/supabase_flutter.dart';

import '../../domain/models/bildirim.dart';

class BildirimRepository {
  BildirimRepository(this._client);

  final SupabaseClient _client;

  /// En yeni önce. Realtime ile güncellenir.
  Stream<List<Bildirim>> izle(String hastaId, {int limit = 100}) => _client
      .from('bildirimler')
      .stream(primaryKey: ['id'])
      .eq('hasta_id', hastaId)
      .order('olusturuldu', ascending: false)
      .limit(limit)
      .map((rows) => rows.map(Bildirim.fromJson).toList());

  Future<void> ustlen(String bildirimId) =>
      _client.rpc('bildirimi_ustlen', params: {'bildirim_id': bildirimId});

  Future<void> goruldu(String bildirimId) =>
      _client.rpc('bildirim_goruldu', params: {'bildirim_id': bildirimId});

  Future<void> geriBildirim(
    String bildirimId,
    GeriBildirim gb, {
    String? not,
  }) => _client.rpc(
    'geri_bildirim_ver',
    params: {'bildirim_id': bildirimId, 'gb': gb.dbAdi, 'not': not},
  );
}
