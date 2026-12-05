import 'package:supabase_flutter/supabase_flutter.dart';

import '../../domain/models/ilac.dart';
import '../../domain/models/notlar.dart';
import '../../domain/models/profil.dart';
import '../../domain/models/takvim_ogesi.dart';

String _tarihMetni(DateTime gun) =>
    '${gun.year}-${gun.month.toString().padLeft(2, '0')}-${gun.day.toString().padLeft(2, '0')}';

class IlacRepository {
  IlacRepository(this._client);

  final SupabaseClient _client;

  Future<List<IlacSaati>> saatler(String hastaId) async {
    final rows = await _client
        .from('ilac_saatleri')
        .select()
        .eq('hasta_id', hastaId)
        .order('saat', ascending: true);
    return rows.map(IlacSaati.fromJson).toList();
  }

  Future<List<IlacKaydi>> kayitlar(
    String hastaId, {
    required DateTime baslangic,
    required DateTime bitis,
  }) async {
    final rows = await _client
        .from('ilac_kayitlari')
        .select()
        .eq('hasta_id', hastaId)
        .gte('tarih', _tarihMetni(baslangic))
        .lte('tarih', _tarihMetni(bitis))
        .order('tarih', ascending: false);
    return rows.map(IlacKaydi.fromJson).toList();
  }

  /// K9: aynı doz ikinci kez kaydedilmez; sonuç `zatenAlindi` döner.
  Future<IlacAlindiSonucu> alindi(
    String ilacSaatiId,
    IlacKaynagi kaynak,
  ) async {
    final sonuc = await _client.rpc(
      'ilac_alindi',
      params: {'ilac_saati_id': ilacSaatiId, 'kaynak': kaynak.dbAdi},
    );
    return IlacAlindiSonucu.fromJson(Map<String, dynamic>.from(sonuc as Map));
  }
}

class TakvimRepository {
  TakvimRepository(this._client);

  final SupabaseClient _client;

  Future<List<TakvimOgesi>> yaklasanlar(
    String hastaId, {
    required DateTime baslangic,
    int gun = 14,
  }) async {
    final rows = await _client
        .from('takvim')
        .select()
        .eq('hasta_id', hastaId)
        .eq('silindi', false)
        .gte('baslangic', baslangic.toUtc().toIso8601String())
        .lte(
          'baslangic',
          baslangic.add(Duration(days: gun)).toUtc().toIso8601String(),
        )
        .order('baslangic', ascending: true);
    return rows.map(TakvimOgesi.fromJson).toList();
  }

  Future<void> ekle({
    required String hastaId,
    required String ekleyenId,
    required KullaniciRolu ekleyenRol,
    required String baslik,
    required DateTime baslangic,
    DateTime? bitis,
    String? yerAdi,
  }) => _client.from('takvim').insert({
    'hasta_id': hastaId,
    'ekleyen_id': ekleyenId,
    'ekleyen_rol': ekleyenRol.name,
    'baslik': baslik,
    'baslangic': baslangic.toUtc().toIso8601String(),
    'bitis': bitis?.toUtc().toIso8601String(),
    'yer_adi': yerAdi,
  });

  Future<void> sil(String id) =>
      _client.from('takvim').update({'silindi': true}).eq('id', id);
}

class NotRepository {
  NotRepository(this._client);

  final SupabaseClient _client;

  Future<List<HastaNotu>> liste(String hastaId) async {
    final rows = await _client
        .from('notlar')
        .select()
        .eq('hasta_id', hastaId)
        .order('zaman', ascending: false)
        .limit(100);
    return rows.map(HastaNotu.fromJson).toList();
  }

  Future<void> ekle({
    required String hastaId,
    required String yazanId,
    required String metin,
  }) => _client.from('notlar').insert({
    'hasta_id': hastaId,
    'yazan_id': yazanId,
    'metin': metin,
  });
}

class MesajRepository {
  MesajRepository(this._client);

  final SupabaseClient _client;

  Stream<List<RefakatciMesaji>> izle(String hastaId) => _client
      .from('refakatci_mesajlari')
      .stream(primaryKey: ['id'])
      .eq('hasta_id', hastaId)
      .limit(50)
      .map((rows) => rows.map(RefakatciMesaji.fromJson).toList());

  Future<void> gonder({
    required String hastaId,
    required String yazanId,
    required String metin,
    DateTime? iletimZamani,
  }) => _client.from('refakatci_mesajlari').insert({
    'hasta_id': hastaId,
    'yazan_id': yazanId,
    'metin': metin,
    'iletim_zamani': iletimZamani?.toUtc().toIso8601String(),
  });
}
