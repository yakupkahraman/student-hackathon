import 'package:supabase_flutter/supabase_flutter.dart';

enum DemoSenaryo {
  ilacSaati('ilac_saati'),
  heartbeatKesildi('heartbeat_kesildi'),
  pilDusuk('pil_dusuk'),
  sohbetDaveti('sohbet_daveti'),
  acilIlerlet('acil_ilerlet'),
  aksamRaporu('aksam_raporu');

  const DemoSenaryo(this.dbAdi);
  final String dbAdi;
}

/// Sahnede demoyu yönetmek için (§11.2). Yalnızca bağlı refakatçi çağırabilir.
class DemoRepository {
  DemoRepository(this._client);

  final SupabaseClient _client;

  Future<void> saatIleriAl(String hastaId, Duration sure) => _client.rpc(
    'demo_saat_ileri',
    params: {'p_hasta_id': hastaId, 'p_dakika': sure.inMinutes},
  );

  Future<void> sifirla(String hastaId) =>
      _client.rpc('demo_sifirla', params: {'p_hasta_id': hastaId});

  Future<void> senaryo(String hastaId, DemoSenaryo senaryo) => _client.rpc(
    'demo_senaryo',
    params: {'p_hasta_id': hastaId, 'p_senaryo': senaryo.dbAdi},
  );
}
