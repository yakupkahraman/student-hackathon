import 'package:supabase_flutter/supabase_flutter.dart';

import '../../domain/models/hasta.dart';
import '../../domain/models/konum.dart';
import '../../domain/models/profil.dart';

/// Hasta kaydı, bağlı refakatçiler, cihaz durumu ve güvenli bölgeler.
// Not: supabase-dart'ta `.order()` varsayılanı azalandır; her çağrıda yön açıkça yazılır.
class HastaRepository {
  HastaRepository(this._client);

  final SupabaseClient _client;

  /// Hasta için kendi kaydı; refakatçi için bağlı olduğu ilk hasta (arayüz şimdilik tek hasta gösterir).
  Future<String?> bagliHastaId(Profil profil) async {
    if (profil.rol == KullaniciRolu.hasta) {
      final row = await _client
          .from('hastalar')
          .select('id')
          .eq('user_id', profil.userId)
          .maybeSingle();
      return row?['id'] as String?;
    }
    final row = await _client
        .from('baglantilar')
        .select('hasta_id')
        .eq('refakatci_id', profil.userId)
        .eq('hasta_onayi', true)
        .eq('refakatci_onayi', true)
        .order('sira', ascending: true)
        .limit(1)
        .maybeSingle();
    return row?['hasta_id'] as String?;
  }

  /// Refakatçi yakınını ekler; hastanın kendi telefonunda gireceği 6 haneli kodu döner.
  /// Aynı refakatçinin kullanılmamış eski kodu geçersiz olur.
  Future<String> davetOlustur({
    required String gercekAd,
    required String takmaAd,
    required Evre evre,
  }) async => await _client.rpc(
    'hasta_daveti_olustur',
    params: {
      'p_gercek_ad': gercekAd,
      'p_takma_ad': takmaAd,
      'p_evre': evre.name,
    },
  ) as String;

  /// Realtime: demo saat kayması değişince iki uygulama da aynı saate geçer.
  Stream<Hasta> izle(String hastaId) => _client
      .from('hastalar')
      .stream(primaryKey: ['id'])
      .eq('id', hastaId)
      .where((rows) => rows.isNotEmpty)
      .map((rows) => Hasta.fromJson(rows.first));

  Future<List<Refakatci>> refakatciler(String hastaId) async {
    final baglantilar = await _client
        .from('baglantilar')
        .select('refakatci_id, sira')
        .eq('hasta_id', hastaId)
        .order('sira', ascending: true);
    final ids = [for (final b in baglantilar) b['refakatci_id'] as String];
    if (ids.isEmpty) return const [];

    final profiller = await _client
        .from('profiller')
        .select()
        .inFilter('user_id', ids);
    final profilById = {
      for (final p in profiller) p['user_id'] as String: Profil.fromJson(p),
    };
    return [
      for (final b in baglantilar)
        if (profilById[b['refakatci_id']] case final profil?)
          Refakatci(sira: b['sira'] as int, profil: profil),
    ];
  }

  Future<Profil?> hastaProfili(String hastaUserId) async {
    final row = await _client
        .from('profiller')
        .select()
        .eq('user_id', hastaUserId)
        .maybeSingle();
    return row == null ? null : Profil.fromJson(row);
  }

  Stream<CihazDurumu?> cihazIzle(String hastaId) => _client
      .from('cihaz_durumu')
      .stream(primaryKey: ['hasta_id'])
      .eq('hasta_id', hastaId)
      .map((rows) => rows.isEmpty ? null : CihazDurumu.fromJson(rows.first));

  Future<void> heartbeat({
    required int? pil,
    required bool konumIzni,
    required bool bildirimIzni,
  }) => _client.rpc(
    'heartbeat',
    params: {
      'pil': pil,
      'konum_izni': konumIzni,
      'bildirim_izni': bildirimIzni,
    },
  );

  Future<List<GuvenliBolge>> guvenliBolgeler(String hastaId) async {
    final rows = await _client
        .from('guvenli_bolgeler')
        .select()
        .eq('hasta_id', hastaId)
        .order('ad', ascending: true);
    return rows.map(GuvenliBolge.fromJson).toList();
  }
}
