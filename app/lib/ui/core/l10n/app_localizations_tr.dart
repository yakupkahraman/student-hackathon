// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Turkish (`tr`).
class AppLocalizationsTr extends AppLocalizations {
  AppLocalizationsTr([String locale = 'tr']) : super(locale);

  @override
  String get appTitle => 'Myosa';

  @override
  String get genericError => 'Bir şey ters gitti. Tekrar deneyin.';

  @override
  String get loginTitle => 'Hesabınızla giriş yapın';

  @override
  String get loginEmail => 'E-posta';

  @override
  String get loginPassword => 'Şifre';

  @override
  String get loginSubmit => 'Giriş yap';

  @override
  String get loginError => 'Giriş yapılamadı. E-posta ve şifreyi kontrol edin.';

  @override
  String get profileMissing => 'Bu hesaba bağlı bir Myosa profili bulunamadı.';

  @override
  String get signOut => 'Çıkış yap';

  @override
  String get noPatient => 'Bu hesaba bağlı bir hasta bulunamadı.';

  @override
  String get add => 'Ekle';

  @override
  String get save => 'Kaydet';

  @override
  String get send => 'Gönder';

  @override
  String get delete => 'Sil';

  @override
  String get levelYellow => 'Bilgi';

  @override
  String get levelOrange => 'Dikkat';

  @override
  String get levelRed => 'Acil';

  @override
  String patientGreeting(String ad) {
    return 'Merhaba $ad! Bir şey sormak istersen Konuş düğmesine bas.';
  }

  @override
  String get patientTalk => 'Konuş';

  @override
  String get patientListening => 'Dinliyorum';

  @override
  String get patientListeningHint => 'Seni dinliyorum, konuşabilirsin.';

  @override
  String get patientThinking => 'Bir bakayım…';

  @override
  String get patientThinkingFiller => 'Hmm, bir bakayım…';

  @override
  String patientAiError(String kisi) {
    return 'Şu an cevap veremiyorum. $kisi arayalım mı?';
  }

  @override
  String get patientAiErrorNoContact =>
      'Şu an cevap veremiyorum. Biraz sonra tekrar deneyelim.';

  @override
  String get patientMicError => 'Seni duyamadım. Mikrofon izni gerekiyor.';

  @override
  String patientCall(String kisi) {
    return '$kisi ara';
  }

  @override
  String get patientFamily => 'Yakınını';

  @override
  String get patientEmergency => 'ACİL';

  @override
  String get patientEmergencyHold =>
      'Acil yardım için düğmeyi 2 saniye basılı tut.';

  @override
  String get patientEmergencyStarted => 'Yardım çağrıldı';

  @override
  String get patientAreYouOk => 'İyi misin?';

  @override
  String get patientImOk => 'İyiyim';

  @override
  String get patientNeedHelp => 'Yardım lazım';

  @override
  String patientHelpComing(String kisi) {
    return '$kisi haberdar edildi. Sakin ol, yanındayım.';
  }

  @override
  String get patientHelpQuestion =>
      'Yakınlarına ulaşamadım. Acil yardımı arayalım mı?';

  @override
  String get patientYesCall => 'Evet, ara';

  @override
  String get patientNo => 'Hayır, iyiyim';

  @override
  String get patientEmergencyIntro => 'Telefonu açan kişiye şunu oku:';

  @override
  String patientEmergencyScript(String ad, String adres) {
    return 'Adım $ad. Adresim $adres.';
  }

  @override
  String get patientEmergencyNoAddress => 'kayıtlı değil';

  @override
  String patientCallEmergency(String numara) {
    return 'Acil yardımı ara ($numara)';
  }

  @override
  String patientMedDue(String etiket) {
    return '$etiket zamanı. İçtin mi?';
  }

  @override
  String get patientMedTaken => 'İçtim';

  @override
  String patientMedSaved(String etiket) {
    return 'Tamam, $etiket kaydedildi. Teşekkürler.';
  }

  @override
  String patientMedAlreadyTaken(String etiket, String saat) {
    return '$etiket bugün zaten içildi (saat $saat). Tekrar içmene gerek yok.';
  }

  @override
  String get patientNoPlan => 'Bugün başka plan yok.';

  @override
  String patientNextPlan(String saat, String baslik) {
    return 'Sıradaki: $saat $baslik';
  }

  @override
  String get reminderMedTitle => 'İlaç zamanı';

  @override
  String reminderMedBody(String etiket) {
    return '$etiket zamanı geldi.';
  }

  @override
  String get reminderPlanTitle => 'Yaklaşan plan';

  @override
  String reminderPlanBody(String saat, String baslik) {
    return '$saat: $baslik';
  }

  @override
  String caregiverHomeTitle(String ad) {
    return '$ad bugün';
  }

  @override
  String get tabStatus => 'Durum';

  @override
  String get tabAlerts => 'Uyarılar';

  @override
  String get tabMap => 'Harita';

  @override
  String get tabAsk => 'Sor';

  @override
  String get tabMore => 'Daha fazla';

  @override
  String get moreTimeline => 'Zaman çizelgesi';

  @override
  String get moreCalendar => 'Takvim';

  @override
  String get moreMedication => 'İlaçlar';

  @override
  String get moreNotes => 'Notlar';

  @override
  String get moreMessages => 'Mesaj bırak';

  @override
  String get moreReports => 'Raporlar';

  @override
  String get moreDemo => 'Demo paneli';

  @override
  String get statusEmergencyActive => 'Acil durum sürüyor';

  @override
  String get statusNoOpenAlerts => 'Açık uyarı yok.';

  @override
  String get statusLocation => 'Konum';

  @override
  String get statusUnknown => 'Bilinmiyor';

  @override
  String get statusInZone => 'Güvenli bölgede';

  @override
  String get statusOutOfZone => 'Güvenli bölge dışında';

  @override
  String get statusLastSignal => 'Telefondan son sinyal';

  @override
  String get statusBattery => 'Pil';

  @override
  String get statusMedsToday => 'Bugünkü ilaçlar';

  @override
  String get medEmpty => 'Tanımlı ilaç saati yok.';

  @override
  String get medNotTaken => 'Henüz teyit edilmedi';

  @override
  String medTakenAt(String saat, String kaynak) {
    return '$saat · $kaynak';
  }

  @override
  String get medSourceCaregiver => 'Refakatçi verdi';

  @override
  String get medSourceButton => 'Düğmeyle teyit';

  @override
  String get medSourceVoice => 'Sesle teyit';

  @override
  String get medGive => 'Verdim';

  @override
  String get medAlreadyTaken => 'Bu doz bugün zaten kaydedilmiş.';

  @override
  String get medNoDoseInfo =>
      'Myosa ilaç adı ve doz tutmaz; yalnızca saatlerin teyit edilip edilmediğini izler.';

  @override
  String medTakenShort(String saat) {
    return 'Alındı · $saat';
  }

  @override
  String get medNotConfirmed => 'Teyit edilmedi';

  @override
  String get justNow => 'Az önce';

  @override
  String minutesAgo(int n) {
    return '$n dk önce';
  }

  @override
  String hoursAgo(int n) {
    return '$n saat önce';
  }

  @override
  String get alertsEmpty => 'Henüz uyarı yok.';

  @override
  String get alertStatusNew => 'Yeni';

  @override
  String get alertStatusSeen => 'Görüldü';

  @override
  String get alertStatusTaken => 'Üstlenildi';

  @override
  String get alertStatusResolved => 'Çözüldü';

  @override
  String get alertDetailTitle => 'Uyarı';

  @override
  String get alertSourceRule => 'Kural';

  @override
  String get alertSourceAi => 'Yapay zekâ';

  @override
  String get alertEvidence => 'Kanıt';

  @override
  String get alertTakeOver => 'Ben ilgileniyorum';

  @override
  String get alertTakenOverInfo =>
      'Üstlendiniz. Diğer refakatçiler bilgilendirildi.';

  @override
  String get alertFeedbackTitle => 'Bu uyarı doğru muydu?';

  @override
  String get alertCorrect => 'Doğru uyarı';

  @override
  String get alertNormal => 'Normaldi';

  @override
  String get alertNoteHint => 'Not (isteğe bağlı)';

  @override
  String get alertFeedbackSaved => 'Teşekkürler, kaydedildi.';

  @override
  String get mapNoLocation => 'Henüz konum bilgisi yok.';

  @override
  String chatEmpty(String ad) {
    return '$ad hakkında soru sorun. Örneğin: Bugün nasıldı?';
  }

  @override
  String get chatUnavailable => 'Myosa şu an cevap veremiyor.';

  @override
  String get chatHint => 'Bir soru yazın';

  @override
  String get timelineEmpty => 'Henüz olay yok.';

  @override
  String get timelineAlert => 'Uyarı';

  @override
  String get timelineTalk => 'Konuşma';

  @override
  String get timelineZone => 'Bölge değişimi';

  @override
  String get timelineMed => 'İlaç';

  @override
  String get calendarEmpty => 'Yaklaşan plan yok.';

  @override
  String get calendarTitleField => 'Başlık';

  @override
  String get calendarPlaceField => 'Yer (isteğe bağlı)';

  @override
  String get notesExplain =>
      'Notlar Myosa\'nın günlük düzeni anlamasına yardım eder.';

  @override
  String get notesEmpty => 'Henüz not yok.';

  @override
  String get notesHint => 'Örn. Salı günleri pazara gider.';

  @override
  String messagesExplain(String ad) {
    return 'Bıraktığınız mesajı Myosa uygun bir anda $ad için sesli okur.';
  }

  @override
  String get messagesEmpty => 'Henüz mesaj yok.';

  @override
  String messageDelivered(String zaman) {
    return 'İletildi · $zaman';
  }

  @override
  String get messagePending => 'İletilmeyi bekliyor';

  @override
  String get messagesHint => 'Mesajınızı yazın';

  @override
  String get reportCreate => 'Şimdi oluştur';

  @override
  String get reportsEmpty => 'Henüz rapor yok.';

  @override
  String get reportDisclaimer =>
      'Bu bir gözlem raporudur, tıbbi değerlendirme değildir. Endişeniz varsa doktorunuza danışın.';

  @override
  String get reportEvening => 'Akşam raporu';

  @override
  String get reportWeekly => 'Doktor için gözlem özeti';

  @override
  String get reportAlerts => 'Uyarılar';

  @override
  String reportAlertCount(int adet) {
    return '× $adet';
  }

  @override
  String get reportSuggestions => 'Öneriler';

  @override
  String get demoDone => 'Tamam';

  @override
  String demoClock(String zaman) {
    return 'Simüle saat: $zaman';
  }

  @override
  String demoOffset(int dk) {
    return 'Gerçek saatten $dk dk ileri';
  }

  @override
  String get demoLocation => 'Konumu taşı';

  @override
  String get demoHome => 'Ev';

  @override
  String get demoMarket => 'Çarşı';

  @override
  String get demoNear => 'Bölge dışı (yakın)';

  @override
  String get demoFar => 'Uzak';

  @override
  String get demoTime => 'Saati ileri al';

  @override
  String demoForward(int dk) {
    return '+$dk dk';
  }

  @override
  String get demoScenarios => 'Senaryolar';

  @override
  String get demoScMed => 'İlaç saati geldi';

  @override
  String get demoScSilent => 'Telefon sessiz kaldı';

  @override
  String get demoScBattery => 'Pil düşük';

  @override
  String get demoScInvite => 'Sohbet daveti';

  @override
  String get demoScEmergency => 'Acil zincirini ilerlet';

  @override
  String get demoScReport => 'Akşam raporu';

  @override
  String get demoReset => 'Demoyu sıfırla';

  @override
  String get mapAttribution => 'Esri, HERE, Garmin, © OpenStreetMap';
}
