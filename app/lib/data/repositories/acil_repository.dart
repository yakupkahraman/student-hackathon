import 'package:supabase_flutter/supabase_flutter.dart';

import '../../domain/models/acil_olay.dart';
import '../../domain/models/hasta_ciktisi.dart';

/// Acil durum zinciri ve hastaya giden çıktılar.
class AcilRepository {
  AcilRepository(this._client);

  final SupabaseClient _client;

  /// Açık (kapanmamış) en son acil olay; yoksa `null`.
  Stream<AcilOlay?> aktifIzle(String hastaId) => _client
      .from('acil_olaylari')
      .stream(primaryKey: ['id'])
      .eq('hasta_id', hastaId)
      .order('adim_zamani', ascending: false)
      .limit(5)
      .map((rows) {
        final aktifler = rows
            .map(AcilOlay.fromJson)
            .where((o) => o.aktif)
            .toList();
        return aktifler.isEmpty ? null : aktifler.first;
      });

  Future<void> baslat(
    AcilTetikleyici tetikleyici, {
    Map<String, dynamic>? kanit,
  }) => _client.rpc(
    'acil_durum_baslat',
    params: {'tetikleyici': tetikleyici.dbAdi, 'kanit': kanit ?? {}},
  );

  Future<void> iyiMisinCevapla(String olayId, {required bool iyi}) =>
      _client.rpc('iyi_misin_cevapla', params: {'olay_id': olayId, 'iyi': iyi});

  Future<void> yardimAra(String olayId) =>
      _client.rpc('acil_yardim_ara', params: {'olay_id': olayId});

  Stream<List<HastaCiktisi>> ciktilariIzle(String hastaId) => _client
      .from('hasta_ciktilari')
      .stream(primaryKey: ['id'])
      .eq('hasta_id', hastaId)
      .order('olusturuldu', ascending: false)
      .limit(20)
      .map((rows) => rows.map(HastaCiktisi.fromJson).toList());

  Future<void> ciktiOkundu(String ciktiId, {String? cevap}) => _client
      .from('hasta_ciktilari')
      .update({
        'okundu_zamani': DateTime.now().toUtc().toIso8601String(),
        'cevap': ?cevap,
      })
      .eq('id', ciktiId);
}
