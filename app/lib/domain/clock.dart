/// Demo panelinin "saati ileri al" özelliği için tüm zaman hesapları buradan geçer.
/// Kayma `hastalar.demo_saat_farki`'ndan gelir; böylece kural motoruyla aynı saati paylaşırız.
class Clock {
  const Clock([this.offset = Duration.zero]);

  final Duration offset;

  DateTime now() => DateTime.now().add(offset);

  DateTime bugun() {
    final simdi = now();
    return DateTime(simdi.year, simdi.month, simdi.day);
  }
}
