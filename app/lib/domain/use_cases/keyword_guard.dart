/// K2: Açık acil ifadeleri AI'ye gitmeden cihazda yakalar (§9.6).
/// Olumsuz cümleleri ("düşmedim") ayırt etmek AI'nin işidir; burada yanlış pozitif kabul edilir,
/// çünkü kırmızı seviyede duyarlılık önceliklidir.
class KeywordGuard {
  const KeywordGuard(this.ifadeler);

  final List<String> ifadeler;

  bool acilMi(String metin) {
    final normal = normallestir(metin);
    return ifadeler.any((ifade) => normal.contains(normallestir(ifade)));
  }

  /// Türkçe büyük/küçük harf (İ/I) ve fazla boşluk farklarını kaldırır.
  static String normallestir(String metin) => metin
      .replaceAll('İ', 'i')
      .replaceAll('I', 'ı')
      .toLowerCase()
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();
}
