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
  String get welcomeTagline => 'Sen anlat, o hatırlasın.';

  @override
  String get welcomeSubtitle => 'Sevdiğiniz kişinin her gün yanında.';

  @override
  String get welcomeStart => 'Başlayalım';

  @override
  String get haveAccount => 'Hesabınız var mı?';

  @override
  String get noAccount => 'Hesabınız yok mu?';

  @override
  String get loginTitle => 'Tekrar hoş geldiniz';

  @override
  String get loginSubtitle => 'Hesabınıza giriş yapın.';

  @override
  String get loginEmail => 'E-posta';

  @override
  String get loginPassword => 'Şifre';

  @override
  String get loginSubmit => 'Giriş yap';

  @override
  String get loginError => 'Giriş yapılamadı. E-posta ve şifreyi kontrol edin.';

  @override
  String get roleTitle => 'Myosa\'yı kim kullanacak?';

  @override
  String get roleSubtitle => 'Size uygun ekranı hazırlayalım.';

  @override
  String get roleCaregiver => 'Bir yakınıma eşlik ediyorum';

  @override
  String get roleCaregiverDesc =>
      'Hesap açın, yakınınızı ekleyin ve gününü birlikte takip edin.';

  @override
  String get rolePatient => 'Kendim için';

  @override
  String get rolePatientDesc =>
      'Yakınınızın verdiği kodla bağlanın. Siz anlatın, Myosa hatırlasın.';

  @override
  String get codeTitle => 'Bağlantı kodunu girin';

  @override
  String get codeSubtitle =>
      'Kodu yakınınız kendi telefonundaki Myosa\'dan alır. 6 rakamdan oluşur.';

  @override
  String get codeLabel => 'Bağlantı kodu';

  @override
  String get codeSubmit => 'Bağlan';

  @override
  String get codeShort => 'Kod 6 rakamdan oluşur. Rakamların hepsini girin.';

  @override
  String get codeInvalid =>
      'Bu kod çalışmadı. Rakamları kontrol edin ya da yakınınızdan yeni bir kod isteyin.';

  @override
  String get addPatientTitle => 'Yakınınızı ekleyin';

  @override
  String get addPatientSubtitle =>
      'Bilgilerini girin, size onun telefonunda gireceği bir kod verelim.';

  @override
  String get addPatientName => 'Adı soyadı';

  @override
  String get addPatientNickname => 'Takma adı';

  @override
  String get addPatientNicknameHelp =>
      'Raporlarda ve özetlerde gerçek adı yerine bu görünür. Örneğin: A. Hanım';

  @override
  String get addPatientNeed => 'Günlük yardım ihtiyacı';

  @override
  String get needLow => 'Az';

  @override
  String get needMid => 'Orta';

  @override
  String get needHigh => 'Çok';

  @override
  String get addPatientSubmit => 'Kod oluştur';

  @override
  String get addPatientMissing =>
      'Adı soyadı ve takma adı alanlarını doldurun.';

  @override
  String get inviteTitle => 'Bağlantı kodu hazır';

  @override
  String inviteBody(String ad) {
    return '$ad kendi telefonunda Myosa\'yı açıp \"Kendim için\"e dokunsun ve bu kodu girsin. Kod 24 saat geçerli.';
  }

  @override
  String get inviteWaiting => 'Bağlanmasını bekliyoruz…';

  @override
  String get inviteNewCode => 'Yeni kod oluştur';

  @override
  String get signupTitle => 'Hesap oluşturun';

  @override
  String get signupSubtitle => 'Sevdiğiniz kişinin günü sessiz geçmesin.';

  @override
  String get signupName => 'Ad soyad';

  @override
  String get signupPhone => 'Telefon';

  @override
  String get signupPhoneHint =>
      'Hasta ekranındaki arama düğmesi bu numarayı arar.';

  @override
  String signupPasswordHint(int sayi) {
    return 'En az $sayi karakter';
  }

  @override
  String get signupSubmit => 'Hesap oluştur';

  @override
  String get signupMissing =>
      'Ad, telefon, e-posta ve şifre alanlarını doldurun.';

  @override
  String signupShortPassword(int sayi) {
    return 'Şifre en az $sayi karakter olmalı.';
  }

  @override
  String get signupError =>
      'Hesap oluşturulamadı. Bilgileri kontrol edip tekrar deneyin.';

  @override
  String get signupCheckEmailTitle => 'E-postanızı onaylayın';

  @override
  String signupCheckEmail(String eposta) {
    return '$eposta adresine bir onay bağlantısı gönderdik. Bağlantıya dokunduktan sonra giriş yapın.';
  }

  @override
  String get profileMissing => 'Bu hesaba bağlı bir Myosa profili bulunamadı.';

  @override
  String get signOut => 'Çıkış yap';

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
    return 'Merhaba $ad.';
  }

  @override
  String get patientGreetingHint =>
      'Bugün neler yaptın, neler yapacaksın? Sen anlat, ben hatırlayayım. Mikrofona dokun ya da yaz.';

  @override
  String get patientTalk => 'Konuş';

  @override
  String get patientType => 'Yaz';

  @override
  String get patientTypeHint => 'Bir şey yaz…';

  @override
  String get patientSend => 'Gönder';

  @override
  String get patientCloseKeyboard => 'Yazmayı kapat';

  @override
  String get patientListening => 'Dinliyorum';

  @override
  String get patientListeningHint => 'Seni dinliyorum. Anlat, ben hatırlarım.';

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
    return 'Tamam, $etiket içtiğini not ettim. Sorarsan hatırlatırım.';
  }

  @override
  String patientMedAlreadyTaken(String etiket, String saat) {
    return '$etiket bugün içilmiş (saat $saat), not ettim. Tekrar içmene gerek yok.';
  }

  @override
  String get patientNoPlan => 'Bugün başka plan yok.';

  @override
  String patientNextPlan(String saat, String baslik) {
    return 'Sıradaki: $saat $baslik';
  }

  @override
  String get patientAccountTitle => 'Hesabım';

  @override
  String get patientAccountOpen => 'Hesabımı aç';

  @override
  String get patientYourCaregiver => 'Yakının';

  @override
  String get patientNoCaregiver => 'Bağlı yakın yok';

  @override
  String get patientSignOutTitle => 'Çıkış yapılsın mı?';

  @override
  String get patientSignOutBody =>
      'Tekrar bağlanmak için yakınından yeni bir kod alman gerekir.';

  @override
  String get cancel => 'Vazgeç';

  @override
  String get patientTodayMeds => 'İlaçlar';

  @override
  String patientMedsProgress(int alinan, int toplam) {
    return '$alinan / $toplam içildi';
  }

  @override
  String get patientNoMeds => 'İlaç yok';

  @override
  String get patientNextTitle => 'Sıradaki';

  @override
  String get patientNoPlanShort => 'Plan yok';

  @override
  String get patientAskToday => 'Ben ne yapıyordum?';

  @override
  String get patientAskMeds => 'İlaçlarımı içtim mi?';

  @override
  String get patientAskChat => 'Biraz sohbet edelim';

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
  String statusOpenAlerts(int sayi) {
    String _temp0 = intl.Intl.pluralLogic(
      sayi,
      locale: localeName,
      other: '$sayi açık uyarı',
    );
    return '$_temp0';
  }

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
    return '$ad ne anlattıysa Myosa hatırlıyor.';
  }

  @override
  String get askTitle => 'Myosa\'ya sor';

  @override
  String get askHowWasDay => 'Bugün nasıldı?';

  @override
  String get askMeds => 'İlaçlarını içti mi?';

  @override
  String get askWhere => 'Bugün nereye gitti?';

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
      'Alışkanlıklarını yazın; Myosa onun gününü bu notlarla daha iyi anlar.';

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
