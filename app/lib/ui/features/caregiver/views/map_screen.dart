import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../config/constants.dart';
import '../../../core/l10n/app_localizations.dart';
import '../../../core/theme/myosa_icons.dart';
import '../../../core/theme/tokens.dart';
import '../../../core/widgets/common.dart';
import '../view_models/caregiver_view_models.dart';

/// Güvenli bölgeler, bugünkü rota ve son konum (Esri karoları).
class MapScreen extends ConsumerWidget {
  const MapScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final veri = ref.watch(mapViewModelProvider);
    final son = veri.sonKonum;
    final hasta = veri.hasta;
    final merkez = son != null
        ? LatLng(son.enlem, son.boylam)
        : hasta != null && hasta.evKonumuVar
        ? LatLng(hasta.evEnlem!, hasta.evBoylam!)
        : LatLng(DemoKonumlari.ev.enlem, DemoKonumlari.ev.boylam);

    return Column(
      children: [
        Expanded(
          child: FlutterMap(
            // Son konum değişince harita oraya ortalansın.
            key: ValueKey(son?.id),
            options: MapOptions(initialCenter: merkez, initialZoom: 14),
            children: [
              TileLayer(
                urlTemplate: HaritaKarolari.url,
                maxNativeZoom: HaritaKarolari.enYuksekZoom,
                userAgentPackageName: 'com.myosa.myosa',
              ),
              CircleLayer(
                circles: [
                  for (final b in veri.bolgeler)
                    CircleMarker(
                      point: LatLng(b.enlem, b.boylam),
                      radius: b.yaricapM.toDouble(),
                      useRadiusInMeter: true,
                      color: MyosaColors.bolgeDolgu,
                      borderColor: MyosaColors.birincil,
                      borderStrokeWidth: MyosaSizes.cizgiInce,
                    ),
                ],
              ),
              if (veri.rota.length > 1)
                PolylineLayer(
                  polylines: [
                    Polyline(
                      points: [
                        for (final k in veri.rota) LatLng(k.enlem, k.boylam),
                      ],
                      strokeWidth: MyosaSizes.cizgiKalin,
                      color: MyosaColors.uyariTuruncu,
                    ),
                  ],
                ),
              MarkerLayer(
                markers: [
                  if (son != null)
                    Marker(
                      point: LatLng(son.enlem, son.boylam),
                      width: MyosaSizes.haritaIsaret,
                      height: MyosaSizes.haritaIsaret,
                      child: const MyosaIkon(
                        MyosaIcons.konum,
                        color: MyosaColors.uyariKirmizi,
                        size: MyosaSizes.haritaIsaret,
                      ),
                    ),
                ],
              ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.all(MyosaSpacing.md),
          child: Row(
            children: [
              MyosaIkon(
                son?.bolgeIci == false ? MyosaIcons.uyari : MyosaIcons.konum,
                color: son?.bolgeIci == false
                    ? MyosaColors.uyariTuruncu
                    : MyosaColors.murekkep,
              ),
              const SizedBox(width: MyosaSpacing.sm),
              Expanded(
                child: Text(
                  son == null
                      ? l10n.mapNoLocation
                      : [
                          son.bolgeIci == true
                              ? (son.bilinenYer ?? l10n.statusInZone)
                              : l10n.statusOutOfZone,
                          Bicim.gunVeSaat(son.zaman),
                        ].join(' · '),
                ),
              ),
              Text(
                l10n.mapAttribution,
                style: const TextStyle(
                  color: MyosaColors.ikincil,
                  fontSize: MyosaTextSize.kucuk,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
